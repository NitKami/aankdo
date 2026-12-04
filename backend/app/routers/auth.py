import secrets
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..datastore import describe_frame, save_frame, user_key, user_prefix
from ..demo_businesses import DATASET_NAMES, DEMOS, generate_demo
from .. import storage
from ..config import today_ist
from ..insights import sales_insights
from ..db import Dataset, User, get_db
from ..security import create_token, current_user, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


class SignupIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=6, max_length=128)
    business_name: str = Field(min_length=1, max_length=160)
    business_type: str = Field(default="shop", max_length=60)


class LoginIn(BaseModel):
    email: str
    password: str


def user_out(user: User) -> dict:
    return {
        "id": user.id, "name": user.name, "email": user.email,
        "business_name": user.business_name, "business_type": user.business_type, "is_demo": bool(user.is_demo),
    }


def _auth_response(user: User) -> dict:
    return {"token": create_token(user.id), "user": user_out(user)}


@router.post("/signup")
def signup(body: SignupIn, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    if "@" not in email:
        raise HTTPException(400, "Please enter a valid email")
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(400, "An account with this email already exists")
    user = User(
        name=body.name.strip(), email=email, password_hash=hash_password(body.password),
        business_name=body.business_name.strip(), business_type=body.business_type,
    )
    db.add(user)
    db.commit()
    return _auth_response(user)


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password")
    return _auth_response(user)


def _cleanup_old_demos(db: Session, older_than_hours: int = 24) -> None:
    """Demo accounts are throwaway: remove ones (and their files) older than a day."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=older_than_hours)
    old = list(db.scalars(select(User).where(User.is_demo == 1, User.created_at < cutoff).limit(200)))
    for u in old:
        try:
            storage.delete_prefix(user_prefix(u.id))
        except Exception:  # noqa: BLE001 - cleanup must never break a demo
            pass
        db.execute(delete(Dataset).where(Dataset.user_id == u.id))
        db.delete(u)
    if old:
        db.commit()


@router.get("/demos")
def list_demos():
    return [{"kind": k, **v} for k, v in DEMOS.items()]


def _short_item(name: str) -> str:
    """'Fortune Mustard Oil 1L' -> 'Fortune Mustard Oil' (drop the pack size)."""
    words = name.split()
    return " ".join(words[:-1]) if len(words) > 1 and any(ch.isdigit() for ch in words[-1]) else name


@lru_cache(maxsize=2)
def _kirana_preview(day: date) -> dict:
    frames = generate_demo("kirana", end=day)
    data = sales_insights(frames["sales"], frames["stock"])
    top = (data.get("pending_udhaar") or [None])[0]
    alerts = (data.get("reorder_alerts") or [])[:2]
    return {
        "date": day.isoformat(),
        "top_udhaar": top and {
            "customer": top["customer"], "amount": top["amount"],
            "since": date.fromisoformat(top["oldest_date"]).strftime("%B"),
        },
        "running_out": [
            {"item": _short_item(a["item"]), "days_left": a["days_left"], "suggested_order": a["suggested_order"]}
            for a in alerts
        ],
    }


@router.get("/demos/preview")
def demo_preview():
    """Today's real numbers from the kirana demo, for the example on the landing page.

    The demo data is generated fresh each day, so these always match what the demo answers.
    """
    return _kirana_preview(today_ist())


@router.post("/demo")
def demo(kind: str = "kirana", db: Session = Depends(get_db)):
    """Create a fresh demo account for one business type, preloaded with 6 months of data."""
    if kind not in DEMOS:
        raise HTTPException(400, f"Unknown demo. Choose one of: {', '.join(DEMOS)}")
    _cleanup_old_demos(db)
    meta = DEMOS[kind]
    user = User(
        name=meta["owner_name"], email=f"demo-{secrets.token_hex(6)}@demo.aankdo",
        password_hash=hash_password(secrets.token_urlsafe(16)),
        business_name=meta["business_name"], business_type=kind, is_demo=1,
    )
    db.add(user)
    db.commit()

    frames = generate_demo(kind)
    sales_name, stock_name = DATASET_NAMES[kind]
    for ds_kind, ds_name in (("sales", sales_name), ("stock", stock_name)):
        if ds_kind not in frames or not ds_name:
            continue
        df = frames[ds_kind]
        key = user_key(user.id, f"{ds_kind}_demo.csv")
        save_frame(df, key)
        db.add(Dataset(user_id=user.id, name=ds_name, kind=ds_kind, path=key, rows=len(df), columns=describe_frame(df)))
    db.commit()
    return _auth_response(user)


@router.get("/me")
def me(user: User = Depends(current_user)):
    return user_out(user)
