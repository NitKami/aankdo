import json

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import agent, ledger, llm
from ..config import today_ist
from ..datastore import clean_dataframe, describe_frame, load_frame, save_frame, user_key
from ..db import Dataset, User, get_db
from ..insights import sales_insights
from ..security import current_user
from .data import dataset_out, user_datasets, user_frames

router = APIRouter(prefix="/api/ai", tags=["ai"])

ALLOWED_IMAGES = {"image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"}


def _ai_guard(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except llm.AIUnavailable as e:
        raise HTTPException(503, str(e)) from e
    except json.JSONDecodeError as e:
        raise HTTPException(502, "The AI returned an unexpected response. Please try again.") from e
    except Exception as e:  # noqa: BLE001 - network / quota errors from the AI provider
        raise HTTPException(502, f"AI service error: {type(e).__name__}. Please try again in a moment.") from e


class ChatIn(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    history: list[dict] = Field(default_factory=list)


@router.post("/chat")
def chat(body: ChatIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    frames = user_frames(db, user)
    business = f"{user.business_name} ({user.business_type})"
    return _ai_guard(agent.answer, body.question, frames, business, body.history)


@router.get("/summary")
def summary(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Three plain-language takeaways from the dashboard numbers."""
    datasets = user_datasets(db, user)
    sales_ds = next((d for d in reversed(datasets) if d.kind == "sales"), None)
    if not sales_ds:
        return {"points": []}
    stock_ds = next((d for d in reversed(datasets) if d.kind == "stock"), None)
    data = sales_insights(load_frame(sales_ds.path), load_frame(stock_ds.path) if stock_ds else None)
    data.pop("roles", None)
    prompt = (
        f"Business: {user.business_name} ({user.business_type}). Dashboard numbers as JSON:\n"
        f"{json.dumps(data, default=str)[:12000]}\n\n"
        "Give the owner the 3 most useful takeaways for this week. Each must cite a number from the data "
        "and suggest one action. Reply as JSON: {\"points\": [{\"title\": \"<5 words>\", \"detail\": \"<1-2 sentences>\"}]}"
    )
    result = _ai_guard(llm.generate_json, prompt)
    return {"points": (result.get("points") or [])[:3]}


@router.post("/ledger/scan")
async def scan_ledger(file: UploadFile = File(...), user: User = Depends(current_user)):
    content = await file.read()
    if len(content) > 8 * 1024 * 1024:
        raise HTTPException(400, "Image is too large (limit 8 MB)")
    mime = file.content_type or "image/jpeg"
    if mime not in ALLOWED_IMAGES:
        raise HTTPException(400, "Please upload a photo (JPG, PNG, WEBP or HEIC)")
    return _ai_guard(ledger.scan, content, mime)


class LedgerRow(BaseModel):
    date: str | None = None
    customer: str | None = None
    item: str
    quantity: float | None = None
    unit: str | None = None
    rate: float | None = None
    amount: float | None = None
    payment_mode: str | None = None


class LedgerSaveIn(BaseModel):
    rows: list[LedgerRow] = Field(min_length=1, max_length=500)


@router.post("/ledger/save")
def save_ledger(body: LedgerSaveIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Append reviewed rows to the latest sales register (or start a new one)."""
    new = pd.DataFrame([r.model_dump() for r in body.rows])
    # Columns that are empty in every row arrive as object dtype; make them numeric so
    # quantity x rate (and the later merge) work even when a khata page only has amounts.
    for col in ("quantity", "rate", "amount"):
        new[col] = pd.to_numeric(new[col], errors="coerce").astype("float64")
    new["date"] = pd.to_datetime(new["date"], errors="coerce").fillna(pd.Timestamp(today_ist()))
    new["customer"] = new["customer"].fillna("Walk-in")
    new["payment_mode"] = new["payment_mode"].fillna("Cash")
    missing_amt = new["amount"].isna() & new["quantity"].notna() & new["rate"].notna()
    new.loc[missing_amt, "amount"] = new.loc[missing_amt, "quantity"] * new.loc[missing_amt, "rate"]
    new["source"] = "photo"

    sales_ds = next((d for d in reversed(user_datasets(db, user)) if d.kind == "sales"), None)
    if sales_ds:
        existing = load_frame(sales_ds.path)
        if "credit_status" in existing.columns:
            new["credit_status"] = new["payment_mode"].map(lambda m: "Pending" if m == "Udhaar" else "")
        merged = pd.concat([existing, new], ignore_index=True)
        save_frame(merged, sales_ds.path)
        sales_ds.rows = len(merged)
        sales_ds.columns = describe_frame(merged)
        db.commit()
        return {"added": len(new), "dataset": dataset_out(sales_ds)}

    df = clean_dataframe(new)
    path = user_key(user.id, "sales_digitised.csv")
    save_frame(df, path)
    d = Dataset(user_id=user.id, name="Digitised ledger", kind="sales", path=path,
                rows=len(df), columns=describe_frame(df))
    db.add(d)
    db.commit()
    return {"added": len(new), "dataset": dataset_out(d)}
