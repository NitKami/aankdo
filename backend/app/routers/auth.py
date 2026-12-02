import secrets

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import sample_data
from ..datastore import describe_frame, save_frame, user_dir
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


@router.post("/demo")
def demo(db: Session = Depends(get_db)):
    """Create a fresh demo account for Sharma Kirana Store, preloaded with 6 months of data."""
    user = User(
        name="Ramesh Sharma", email=f"demo-{secrets.token_hex(6)}@demo.aankdo",
        password_hash=hash_password(secrets.token_urlsafe(16)),
        business_name="Sharma Kirana Store", business_type="kirana", is_demo=1,
    )
    db.add(user)
    db.commit()

    sales, stock = sample_data.generate()
    folder = user_dir(user.id)
    for name, kind, df in (("Sales register (last 6 months)", "sales", sales), ("Stock register", "stock", stock)):
        path = folder / f"{kind}_demo.csv"
        save_frame(df, path)
        db.add(Dataset(user_id=user.id, name=name, kind=kind, path=str(path), rows=len(df), columns=describe_frame(df)))
    db.commit()
    return _auth_response(user)


@router.get("/me")
def me(user: User = Depends(current_user)):
    return user_out(user)
