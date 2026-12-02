import uuid
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import agent
from ..config import settings
from ..datastore import describe_frame, detect_kind, detect_roles, load_frame, read_upload, save_frame, user_dir
from ..db import Dataset, User, get_db
from ..insights import sales_insights
from ..security import current_user

router = APIRouter(prefix="/api/datasets", tags=["datasets"])


def dataset_out(d: Dataset) -> dict:
    return {
        "id": d.id, "name": d.name, "kind": d.kind, "rows": d.rows,
        "columns": d.columns, "created_at": d.created_at.isoformat() if d.created_at else None,
    }


def get_owned(db: Session, user: User, dataset_id: int) -> Dataset:
    d = db.get(Dataset, dataset_id)
    if not d or d.user_id != user.id:
        raise HTTPException(404, "Dataset not found")
    return d


def user_datasets(db: Session, user: User) -> list[Dataset]:
    return list(db.scalars(select(Dataset).where(Dataset.user_id == user.id).order_by(Dataset.id)))


def user_frames(db: Session, user: User, ids: list[int] | None = None) -> dict[str, pd.DataFrame]:
    """Load the user's datasets as named dataframes: `sales`, `stock`, or `data_<id>`."""
    frames: dict[str, pd.DataFrame] = {}
    for d in user_datasets(db, user):
        if ids and d.id not in ids:
            continue
        name = d.kind if d.kind in {"sales", "stock"} and d.kind not in frames else f"{d.kind}_{d.id}"
        frames[name] = load_frame(d.path)
    return frames


@router.get("")
def list_datasets(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return [dataset_out(d) for d in user_datasets(db, user)]


@router.post("/upload")
async def upload(
    file: UploadFile = File(...),
    name: str = Form(""),
    kind: str = Form("auto"),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    content = await file.read()
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(400, f"File is too large (limit {settings.max_upload_mb} MB)")
    try:
        df = read_upload(file.filename or "upload.csv", content)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, f"Could not read this file: {e}") from e

    kind = detect_kind(list(df.columns)) if kind == "auto" else kind
    if kind not in {"sales", "stock", "other"}:
        kind = "other"
    path = user_dir(user.id) / f"{kind}_{uuid.uuid4().hex[:10]}.csv"
    save_frame(df, path)
    d = Dataset(
        user_id=user.id, name=(name or Path(file.filename or "Upload").stem)[:160], kind=kind,
        path=str(path), rows=len(df), columns=describe_frame(df),
    )
    db.add(d)
    db.commit()
    return {**dataset_out(d), "recognised": detect_roles(list(df.columns))}


@router.get("/{dataset_id}/preview")
def preview(dataset_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    d = get_owned(db, user, dataset_id)
    df = load_frame(d.path)
    return {**dataset_out(d), "table": agent.to_table(df.head(50)), "recognised": detect_roles(list(df.columns))}


@router.delete("/{dataset_id}")
def delete(dataset_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    d = get_owned(db, user, dataset_id)
    Path(d.path).unlink(missing_ok=True)
    db.delete(d)
    db.commit()
    return {"ok": True}


@router.get("/insights/dashboard")
def dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)):
    datasets = user_datasets(db, user)
    sales_ds = next((d for d in reversed(datasets) if d.kind == "sales"), None)
    if not sales_ds:
        return {"empty": True}
    stock_ds = next((d for d in reversed(datasets) if d.kind == "stock"), None)
    sales = load_frame(sales_ds.path)
    stock = load_frame(stock_ds.path) if stock_ds else None
    result = sales_insights(sales, stock)
    result["sources"] = {"sales": sales_ds.name, "stock": stock_ds.name if stock_ds else None}
    return result
