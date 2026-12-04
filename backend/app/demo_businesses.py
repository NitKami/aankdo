"""Demo businesses for different kinds of owners.

Each demo is a realistic six-month record for one type of small Indian business, with
patterns built in so the dashboard and the AI have something real to find: weekly rhythms,
seasonal spikes, customers who pay late, and (for shops) stock that is running low or stuck.

The kirana demo lives in sample_data.py; the others are described by a `Spec` and produced
by one shared generator.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Callable

import numpy as np
import pandas as pd

from .config import today_ist

from . import sample_data

DIWALI = date(2026, 11, 8)

FIRST = ["Aarav", "Vivaan", "Aditya", "Ishaan", "Kabir", "Rohan", "Arjun", "Karan", "Rahul", "Siddharth",
         "Ananya", "Diya", "Isha", "Kavya", "Meera", "Priya", "Riya", "Sneha", "Tanya", "Neha",
         "Amit", "Vikram", "Sanjay", "Pooja", "Sunita", "Rekha", "Manish", "Deepak", "Nidhi", "Shreya"]
LAST = ["Sharma", "Verma", "Gupta", "Singh", "Kumar", "Jain", "Mehta", "Arora", "Khanna", "Malhotra",
        "Bansal", "Yadav", "Chauhan", "Kapoor", "Saini", "Joshi", "Rawat", "Bhatia", "Sethi", "Goyal"]


def _names(rng: np.random.Generator, n: int) -> list[str]:
    seen: set[str] = set()
    while len(seen) < n:
        seen.add(f"{rng.choice(FIRST)} {rng.choice(LAST)}")
    return sorted(seen)


def _festive(day: date) -> float:
    """0..1, peaking at Diwali."""
    return max(0.0, 1 - abs((day - DIWALI).days) / 12)


def _monsoon(day: date) -> float:
    """0..1 during the July-September monsoon (fevers, dengue season)."""
    return 1.0 if day.month in (7, 8, 9) else 0.0


@dataclass
class Spec:
    kind: str
    business_name: str
    owner_name: str
    customer_col: str
    item_col: str
    items: list[tuple]                       # (name, category, unit, rate, cost, weight)
    bills_per_day: float
    weekday: list[float]                     # Monday..Sunday multipliers
    regular_share: float = 0.7
    n_customers: int = 120
    walk_in: str = "Walk-in"
    upi_share: float = 0.6
    credit_share: float = 0.12               # share of regular customers' bills on credit
    slow_payer_share: float = 0.1
    items_per_bill: tuple[int, int] = (1, 2)
    qty_choices: tuple[int, ...] = (1,)
    day_boost: Callable[[date, int], float] = lambda day, d: 1.0          # whole-day traffic
    item_boost: Callable[[date, str], float] = lambda day, name: 1.0     # per-item mix
    stock: bool = False
    low_stock: set[str] = field(default_factory=set)
    stopped_selling: set[str] = field(default_factory=set)              # no sales in last 45 days


def _generate(spec: Spec, end: date, days: int = 183, seed: int = 11) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    start = end - timedelta(days=days - 1)
    customers = _names(rng, spec.n_customers)
    slow = set(rng.choice(customers, size=max(1, int(len(customers) * spec.slow_payer_share)), replace=False))
    names = [i[0] for i in spec.items]
    base_w = np.array([i[5] for i in spec.items], dtype=float)
    rows, bill_no = [], 5000

    for d in range(days):
        day = start + timedelta(days=d)
        mult = spec.weekday[day.weekday()] * spec.day_boost(day, d) * (1 + 0.15 * d / days)
        if mult <= 0:
            continue
        w = base_w * np.array([spec.item_boost(day, n) for n in names])
        if d > days - 45:
            for i, n in enumerate(names):
                if n in spec.stopped_selling:
                    w[i] = 0
        if w.sum() <= 0:
            continue
        p = w / w.sum()
        for _ in range(int(rng.poisson(spec.bills_per_day * mult))):
            bill_no += 1
            regular = rng.random() < spec.regular_share
            cust = rng.choice(customers) if regular else spec.walk_in
            if regular and rng.random() < (spec.credit_share * 2.5 if cust in slow else spec.credit_share):
                mode = "Udhaar"
            else:
                mode = "UPI" if rng.random() < spec.upi_share else rng.choice(["Cash", "Card"], p=[0.75, 0.25])
            lo, hi = spec.items_per_bill
            n_items = min(int(rng.integers(lo, hi + 1)), int((p > 0).sum()))
            for idx in rng.choice(len(names), size=n_items, replace=False, p=p):
                name, cat, unit, rate, _, _ = spec.items[idx]
                qty = int(rng.choice(spec.qty_choices))
                rows.append([day, f"B{bill_no}", cust, name, cat, qty, unit, rate, qty * rate, mode])

    sales = pd.DataFrame(rows, columns=["date", "bill_no", spec.customer_col, spec.item_col, "category",
                                        "quantity", "unit", "rate", "amount", "payment_mode"])
    age = (pd.Timestamp(end) - pd.to_datetime(sales["date"])).dt.days
    is_credit = sales["payment_mode"] == "Udhaar"
    is_slow = sales[spec.customer_col].isin(slow)
    paid = rng.random(len(sales)) < np.where(is_slow, np.clip(age / 50, 0, 0.9), np.clip(age / 20, 0, 0.97))
    sales["credit_status"] = np.where(is_credit, np.where(paid, "Paid", "Pending"), "")
    sales["date"] = pd.to_datetime(sales["date"])
    out = {"sales": sales}

    if spec.stock:
        last30 = sales[sales["date"] > pd.Timestamp(end) - pd.Timedelta(days=30)]
        daily = last30.groupby(spec.item_col)["quantity"].sum() / 30
        stock_rows = []
        for name, cat, unit, rate, cost, _ in spec.items:
            if unit == "service":
                continue
            per_day = float(daily.get(name, 0))
            if name in spec.low_stock:
                qty = max(1, int(per_day * rng.uniform(1.5, 4)))
            elif per_day == 0:
                qty = int(rng.integers(6, 20))
            else:
                qty = max(3, int(per_day * rng.uniform(12, 30)))
            stock_rows.append([name, cat, unit, qty, max(3, int(per_day * 7)), cost, rate])
        out["stock"] = pd.DataFrame(stock_rows, columns=["item", "category", "unit", "current_stock",
                                                         "reorder_level", "cost_price", "selling_price"])
    return out


# ---------------------------------------------------------------- business types

PHARMACY = Spec(
    kind="pharmacy", business_name="Sharma Medical Store", owner_name="Anil Sharma",
    customer_col="customer", item_col="item", bills_per_day=55, regular_share=0.45, n_customers=90,
    weekday=[1, 1, 1, 1, 1, 1.1, 0.8], items_per_bill=(1, 4), qty_choices=(1, 1, 2, 3),
    credit_share=0.12, upi_share=0.6, stock=True,
    items=[
        ("Dolo 650 (strip of 15)", "Fever & pain", "strip", 32, 26, 12),
        ("Crocin Advance (strip)", "Fever & pain", "strip", 30, 24, 6),
        ("Azithral 500 (strip of 5)", "Antibiotics", "strip", 120, 98, 4),
        ("Augmentin 625 (strip of 10)", "Antibiotics", "strip", 225, 185, 3),
        ("Pan-D (strip of 15)", "Gastro", "strip", 180, 148, 6),
        ("Digene Gel 200ml", "Gastro", "bottle", 145, 120, 3),
        ("Electral ORS sachet", "Hydration", "sachet", 22, 17, 7),
        ("Metformin 500 (strip of 20)", "Diabetes", "strip", 62, 48, 6),
        ("Glucometer strips (50)", "Diabetes", "box", 899, 760, 0.5),
        ("Amlodipine 5 (strip of 30)", "Blood pressure", "strip", 75, 58, 5),
        ("Thyronorm 50 (bottle of 100)", "Thyroid", "bottle", 210, 172, 3),
        ("Benadryl Cough Syrup 150ml", "Cough & cold", "bottle", 125, 102, 5),
        ("Vicks Vaporub 50ml", "Cough & cold", "jar", 160, 132, 3),
        ("Limcee Vitamin C (strip)", "Vitamins", "strip", 28, 21, 5),
        ("Shelcal 500 (strip of 15)", "Vitamins", "strip", 130, 104, 3),
        ("Band-Aid (pack of 10)", "First aid", "pack", 45, 34, 3),
        ("Dettol Antiseptic 250ml", "First aid", "bottle", 140, 116, 2),
        ("Omron BP Monitor", "Devices", "piece", 2150, 1850, 0.25),
        ("Hand Sanitizer 500ml", "Hygiene", "bottle", 180, 140, 0.4),
        ("N95 Masks (pack of 5)", "Hygiene", "pack", 250, 190, 0.3),
    ],
    item_boost=lambda day, n: (2.2 if _monsoon(day) and any(k in n for k in ("Dolo", "Crocin", "ORS", "Azithral")) else 1.0),
    low_stock={"Dolo 650 (strip of 15)", "Electral ORS sachet", "Metformin 500 (strip of 20)"},
    stopped_selling={"Hand Sanitizer 500ml", "N95 Masks (pack of 5)"},
)

GYM = Spec(
    kind="gym", business_name="FitZone Gym", owner_name="Rohit Malhotra",
    customer_col="member", item_col="service", bills_per_day=4.5, regular_share=0.92, n_customers=160,
    walk_in="Day-pass visitor", weekday=[1.3, 1.1, 1, 1, 0.9, 0.8, 0.5], items_per_bill=(1, 2),
    credit_share=0.14, slow_payer_share=0.12, upi_share=0.7, stock=True,
    items=[
        ("Monthly membership", "Membership", "service", 1500, 0, 10),
        ("Quarterly membership", "Membership", "service", 4000, 0, 4),
        ("Half-yearly membership", "Membership", "service", 7500, 0, 1.5),
        ("Annual membership", "Membership", "service", 12000, 0, 0.8),
        ("Personal training (8 sessions)", "Personal training", "service", 6000, 0, 2),
        ("Diet consultation", "Personal training", "service", 800, 0, 1.2),
        ("Day pass", "Membership", "service", 200, 0, 2.5),
        ("Whey protein 1kg", "Supplements", "jar", 2800, 2300, 1.5),
        ("BCAA 300g", "Supplements", "jar", 1600, 1250, 0.7),
        ("Protein bar", "Supplements", "piece", 120, 85, 3),
        ("Shaker bottle", "Merchandise", "piece", 350, 180, 0.6),
        ("Gym gloves", "Merchandise", "pair", 450, 260, 0.4),
        ("FitZone T-shirt", "Merchandise", "piece", 599, 280, 0.2),
    ],
    # New-year resolutions don't apply (Jun-Dec), but post-Diwali "get fit for weddings" does
    day_boost=lambda day, d: 1 + (0.4 if day.month == 11 and day.day > 10 else 0) + (0.5 if day.day <= 5 else 0),
    low_stock={"Whey protein 1kg", "Protein bar"},
    stopped_selling={"FitZone T-shirt"},
)

CLINIC = Spec(
    kind="clinic", business_name="Dr. Mehta's Family Clinic", owner_name="Dr. Kavita Mehta",
    customer_col="patient", item_col="service", bills_per_day=34, regular_share=0.6, n_customers=220,
    walk_in="New patient", weekday=[1.2, 1, 1, 1, 1, 1.1, 0], items_per_bill=(1, 2),
    credit_share=0.05, upi_share=0.65,
    items=[
        ("General consultation", "Consultation", "service", 500, 0, 12),
        ("Follow-up visit", "Consultation", "service", 300, 0, 7),
        ("CBC blood test", "Lab tests", "service", 350, 0, 4),
        ("Dengue NS1 test", "Lab tests", "service", 650, 0, 1),
        ("Lipid profile", "Lab tests", "service", 700, 0, 1.5),
        ("Thyroid profile", "Lab tests", "service", 600, 0, 1.5),
        ("HbA1c (diabetes)", "Lab tests", "service", 500, 0, 1.5),
        ("ECG", "Procedures", "service", 400, 0, 1),
        ("Wound dressing", "Procedures", "service", 250, 0, 1.2),
        ("Nebulisation", "Procedures", "service", 300, 0, 1),
        ("Vaccination", "Preventive", "service", 1200, 0, 0.8),
        ("Annual health check-up", "Preventive", "service", 2500, 0, 0.5),
    ],
    day_boost=lambda day, d: 1 + 0.45 * _monsoon(day),
    item_boost=lambda day, n: (4.0 if _monsoon(day) and ("Dengue" in n or "CBC" in n) else 1.0)
                              * (0.1 if "Dengue" in n and not _monsoon(day) else 1.0)
                              * (2.0 if "Nebulisation" in n and day.month in (11, 12) else 1.0),  # Delhi smog
)

COACHING = Spec(
    kind="coaching", business_name="Bright Future Coaching Centre", owner_name="Sanjay Verma",
    customer_col="student", item_col="course", bills_per_day=6, regular_share=0.97, n_customers=140,
    walk_in="Enquiry", weekday=[1.1, 1, 1, 1, 1, 1.2, 0.4], items_per_bill=(1, 1),
    credit_share=0.18, slow_payer_share=0.15, upi_share=0.75,
    items=[
        ("JEE Main batch (monthly fee)", "Engineering", "month", 8000, 0, 5),
        ("NEET batch (monthly fee)", "Medical", "month", 8500, 0, 5),
        ("Class 10 Maths & Science", "School", "month", 2500, 0, 7),
        ("Class 12 Physics", "School", "month", 3000, 0, 4),
        ("Class 12 Accounts", "School", "month", 2800, 0, 3),
        ("Spoken English", "Skills", "month", 2000, 0, 2),
        ("Mock test series", "Tests", "package", 1500, 0, 2),
        ("Study material set", "Material", "set", 800, 0, 2.5),
        ("Registration fee", "Admission", "one-time", 1000, 0, 1),
    ],
    # Fees are paid in the first ten days of the month; admissions peak in June-July
    day_boost=lambda day, d: (3.0 if day.day <= 10 else 0.35) * (1.6 if day.month in (6, 7) else 1.0),
    item_boost=lambda day, n: (3.0 if day.month in (6, 7) and n in ("Registration fee", "Study material set") else 1.0)
                              * (2.0 if day.month in (11, 12) and n == "Mock test series" else 1.0),
)

SALON = Spec(
    kind="salon", business_name="Glamour Unisex Salon", owner_name="Pooja Kapoor",
    customer_col="client", item_col="service", bills_per_day=16, regular_share=0.6, n_customers=180,
    walk_in="Walk-in", weekday=[0.6, 0.7, 0.8, 0.9, 1.1, 1.6, 1.7], items_per_bill=(1, 3),
    credit_share=0.04, upi_share=0.7, stock=True,
    items=[
        ("Men's haircut", "Hair", "service", 250, 0, 10),
        ("Women's haircut", "Hair", "service", 600, 0, 5),
        ("Beard trim", "Hair", "service", 150, 0, 6),
        ("Hair colour (global)", "Hair", "service", 1800, 0, 2),
        ("Keratin treatment", "Hair", "service", 4500, 0, 0.6),
        ("Cleanup", "Skin", "service", 700, 0, 3),
        ("Facial", "Skin", "service", 1200, 0, 3),
        ("Manicure & pedicure", "Hands & feet", "service", 900, 0, 2.5),
        ("Waxing (full arms)", "Skin", "service", 450, 0, 3),
        ("Bridal makeup", "Makeup", "service", 15000, 0, 0.04),
        ("Party makeup", "Makeup", "service", 3000, 0, 0.35),
        ("L'Oreal shampoo 250ml", "Products", "bottle", 450, 330, 0.8),
        ("Hair serum 100ml", "Products", "bottle", 650, 470, 0.6),
        ("Face wash 100ml", "Products", "tube", 299, 210, 0.5),
    ],
    # Diwali and the Nov-Dec wedding season
    day_boost=lambda day, d: 1 + 0.6 * _festive(day) + (0.25 if day.month in (11, 12) else 0),
    item_boost=lambda day, n: (3.0 if "makeup" in n.lower() and day.month in (11, 12) else 1.0)
                              * (3.0 if ("Facial" in n or "Hair colour" in n) and _festive(day) > 0 else 1.0),
    low_stock={"L'Oreal shampoo 250ml"},
    stopped_selling={"Face wash 100ml"},
)

SPECS = {s.kind: s for s in (PHARMACY, GYM, CLINIC, COACHING, SALON)}

DEMOS = {
    "kirana": {"label": "Kirana store", "business_name": "Sharma Kirana Store", "owner_name": "Ramesh Sharma"},
    **{k: {"label": label, "business_name": s.business_name, "owner_name": s.owner_name}
       for k, s, label in [
           ("pharmacy", PHARMACY, "Medical store"), ("gym", GYM, "Gym"), ("clinic", CLINIC, "Clinic"),
           ("coaching", COACHING, "Coaching centre"), ("salon", SALON, "Salon"),
       ]},
}

DATASET_NAMES = {
    "kirana": ("Sales register (last 6 months)", "Stock register"),
    "pharmacy": ("Sales register (last 6 months)", "Medicine stock"),
    "gym": ("Fees & sales (last 6 months)", "Supplement stock"),
    "clinic": ("Patient billing (last 6 months)", None),
    "coaching": ("Fee collection (last 6 months)", None),
    "salon": ("Billing (last 6 months)", "Product stock"),
}


def generate_demo(kind: str, end: date | None = None) -> dict[str, pd.DataFrame]:
    """Return {"sales": df, optionally "stock": df} for a demo business type."""
    end = end or today_ist()
    if kind == "kirana":
        sales, stock = sample_data.generate(end=end)
        return {"sales": sales, "stock": stock}
    if kind not in SPECS:
        raise ValueError(f"Unknown demo type: {kind}")
    return _generate(SPECS[kind], end)
