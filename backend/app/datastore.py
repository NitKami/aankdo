"""Reading, cleaning and storing business data files.

Small businesses name their columns in many ways ("Particulars", "Saman", "Rakam", ...).
We normalise column names and map them to a few canonical roles so that the
dashboard works on messy real-world sheets, not just our sample data.
"""
import io
import re
from pathlib import Path

import pandas as pd

from . import storage
from .config import settings

# Canonical role -> list of known column names (after normalisation).
ROLE_ALIASES: dict[str, list[str]] = {
    "date": ["date", "bill_date", "invoice_date", "txn_date", "transaction_date", "dt", "tarikh", "order_date", "day"],
    "item": ["item", "item_name", "product", "product_name", "particulars", "description", "saman", "maal", "sku_name", "service", "course", "plan", "treatment", "test"],
    "category": ["category", "group", "item_group", "department", "type"],
    "quantity": ["quantity", "qty", "units", "matra", "nos", "pcs"],
    "rate": ["rate", "price", "unit_price", "mrp", "selling_price", "bhav"],
    "amount": ["amount", "total", "net_amount", "total_amount", "value", "rakam", "sale_amount", "bill_amount", "revenue", "fees"],
    "customer": ["customer", "customer_name", "party", "party_name", "name", "grahak", "client", "patient", "member", "student", "patient_name", "member_name", "student_name", "client_name"],
    "payment_mode": ["payment_mode", "payment", "mode", "pay_mode", "payment_type"],
    "credit_status": ["credit_status", "udhaar_status", "status", "payment_status"],
    "current_stock": ["current_stock", "stock", "closing_stock", "in_stock", "stock_qty", "balance_qty"],
    "reorder_level": ["reorder_level", "min_stock", "minimum_stock", "reorder_point"],
    "cost_price": ["cost_price", "purchase_price", "cost", "buying_price"],
}


def normalise_column(name: str) -> str:
    name = str(name).strip().lower()
    name = re.sub(r"[^0-9a-z]+", "_", name).strip("_")
    return name or "column"


def detect_roles(columns: list[str]) -> dict[str, str]:
    """Return {role: column_name} for the columns we recognise."""
    roles: dict[str, str] = {}
    for role, aliases in ROLE_ALIASES.items():
        for alias in aliases:
            if alias in columns and alias not in roles.values():
                roles[role] = alias
                break
    return roles


def detect_kind(columns: list[str]) -> str:
    roles = detect_roles(columns)
    if "current_stock" in roles:
        return "stock"
    if "date" in roles and ("amount" in roles or ("quantity" in roles and "rate" in roles)):
        return "sales"
    return "other"


def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    df = df.dropna(how="all").dropna(axis=1, how="all")
    cols, seen = [], {}
    for c in df.columns:
        n = normalise_column(c)
        if n in seen:
            seen[n] += 1
            n = f"{n}_{seen[n]}"
        else:
            seen[n] = 0
        cols.append(n)
    df.columns = cols

    roles = detect_roles(cols)
    if "date" in roles:
        df[roles["date"]] = pd.to_datetime(df[roles["date"]], errors="coerce", dayfirst=True)
    for role in ("quantity", "rate", "amount", "current_stock", "reorder_level", "cost_price"):
        if role in roles:
            col = roles[role]
            if not pd.api.types.is_numeric_dtype(df[col]):
                df[col] = df[col].astype(str).str.replace(r"[₹,\s]|Rs\.?", "", regex=True)
            df[col] = pd.to_numeric(df[col], errors="coerce")
    # Derive amount when only quantity x rate is available
    if "amount" not in roles and "quantity" in roles and "rate" in roles:
        df["amount"] = df[roles["quantity"]] * df[roles["rate"]]
    return df


def read_upload(filename: str, content: bytes) -> pd.DataFrame:
    suffix = Path(filename).suffix.lower()
    if suffix in {".xlsx", ".xlsm", ".xls"}:
        df = pd.read_excel(io.BytesIO(content))
    elif suffix in {".csv", ".txt"}:
        try:
            df = pd.read_csv(io.BytesIO(content))
        except UnicodeDecodeError:
            df = pd.read_csv(io.BytesIO(content), encoding="latin-1")
    else:
        raise ValueError("Please upload a CSV or Excel file (.csv, .xlsx)")
    if len(df) > settings.max_rows:
        raise ValueError(f"File has too many rows (limit {settings.max_rows:,})")
    if df.empty:
        raise ValueError("The file looks empty")
    return clean_dataframe(df)


def user_key(user_id: int, filename: str) -> str:
    """Storage key for one of a user's files, e.g. user_12/sales_ab12.csv."""
    return f"user_{user_id}/{filename}"


def user_prefix(user_id: int) -> str:
    return f"user_{user_id}/"


def save_frame(df: pd.DataFrame, key: str) -> None:
    storage.write_bytes(key, df.to_csv(index=False).encode("utf-8"))


def delete_frame(key: str) -> None:
    storage.delete(key)


def load_frame(key: str) -> pd.DataFrame:
    df = pd.read_csv(io.BytesIO(storage.read_bytes(key)))
    roles = detect_roles(list(df.columns))
    if "date" in roles:
        df[roles["date"]] = pd.to_datetime(df[roles["date"]], errors="coerce")
    return df


def describe_frame(df: pd.DataFrame) -> list[dict]:
    return [{"name": c, "dtype": str(df[c].dtype)} for c in df.columns]
