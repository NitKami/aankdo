"""Realistic demo data for "Sharma Kirana Store", a neighbourhood grocery shop in Delhi.

Six months of bill-level sales (with UPI / cash / udhaar), plus a stock register.
Patterns are baked in on purpose so the dashboard and the AI have something to find:
weekend peaks, a Diwali rush, a few slow-moving items, regular customers with
pending udhaar, and items that are about to run out.
"""
from datetime import date, timedelta

import numpy as np
import pandas as pd

from .config import today_ist

# item, category, unit, selling rate (₹), cost rate (₹), popularity weight
ITEMS = [
    ("Aashirvaad Atta 5kg", "Atta, Rice & Dal", "pack", 285, 262, 9),
    ("India Gate Basmati 1kg", "Atta, Rice & Dal", "pack", 165, 148, 5),
    ("Sona Masoori Rice 5kg", "Atta, Rice & Dal", "pack", 390, 355, 4),
    ("Toor Dal 1kg", "Atta, Rice & Dal", "kg", 168, 152, 7),
    ("Moong Dal 1kg", "Atta, Rice & Dal", "kg", 132, 118, 4),
    ("Chana Dal 1kg", "Atta, Rice & Dal", "kg", 96, 86, 4),
    ("Fortune Mustard Oil 1L", "Oil & Ghee", "bottle", 178, 162, 8),
    ("Fortune Sunflower Oil 1L", "Oil & Ghee", "pouch", 152, 139, 5),
    ("Amul Ghee 500ml", "Oil & Ghee", "pack", 325, 299, 4),
    ("Tata Salt 1kg", "Spices & Salt", "pack", 28, 24, 9),
    ("MDH Garam Masala 100g", "Spices & Salt", "pack", 92, 80, 4),
    ("Everest Haldi 200g", "Spices & Salt", "pack", 64, 55, 5),
    ("Catch Red Chilli 200g", "Spices & Salt", "pack", 78, 67, 4),
    ("Jeera 100g", "Spices & Salt", "pack", 58, 48, 3),
    ("Amul Taaza Milk 1L", "Dairy", "pouch", 68, 64, 14),
    ("Amul Butter 100g", "Dairy", "pack", 58, 53, 6),
    ("Mother Dairy Dahi 400g", "Dairy", "cup", 45, 40, 7),
    ("Amul Paneer 200g", "Dairy", "pack", 95, 86, 5),
    ("Britannia Bread", "Bakery & Snacks", "pack", 50, 44, 9),
    ("Parle-G 250g", "Bakery & Snacks", "pack", 25, 21, 10),
    ("Haldiram Bhujia 200g", "Bakery & Snacks", "pack", 62, 52, 6),
    ("Lays Classic 52g", "Bakery & Snacks", "pack", 20, 16, 8),
    ("Maggi Noodles 4-pack", "Bakery & Snacks", "pack", 60, 52, 8),
    ("Good Day Cashew 200g", "Bakery & Snacks", "pack", 40, 34, 5),
    ("Tata Tea Gold 500g", "Beverages", "pack", 295, 268, 6),
    ("Bru Instant Coffee 100g", "Beverages", "jar", 220, 198, 2),
    ("Coca-Cola 750ml", "Beverages", "bottle", 40, 33, 6),
    ("Frooti 600ml", "Beverages", "bottle", 35, 29, 4),
    ("Surf Excel 1kg", "Household", "pack", 140, 124, 5),
    ("Vim Bar 200g", "Household", "bar", 22, 18, 6),
    ("Harpic 500ml", "Household", "bottle", 99, 87, 3),
    ("Good Knight Refill", "Household", "pack", 85, 74, 3),
    ("Lifebuoy Soap 4-pack", "Personal Care", "pack", 140, 124, 4),
    ("Colgate 200g", "Personal Care", "tube", 110, 97, 5),
    ("Clinic Plus Shampoo 340ml", "Personal Care", "bottle", 210, 188, 2),
    ("Dabur Honey 250g", "Personal Care", "jar", 135, 118, 2),
    # Slow movers - these should show up as dead / slow stock
    ("Kellogg's Muesli 500g", "Breakfast", "pack", 345, 310, 0.3),
    ("Saffola Oats 1kg", "Breakfast", "pack", 199, 178, 0.6),
    ("Diwali Gift Box (Dry Fruits)", "Festive", "box", 650, 560, 0.0),  # sells only around Diwali
    ("Soan Papdi 500g", "Festive", "box", 160, 135, 0.0),               # sells only around Diwali
]

REGULARS = [
    "Gupta ji", "Mehra Aunty", "Verma ji", "Rakesh Kumar", "Sunita Devi", "Anil Sharma", "Pooja Singh",
    "Mohit Jain", "Kavita Arora", "Ramesh Yadav", "Neha Kapoor", "Suresh Bansal", "Priya Malhotra",
    "Deepak Chauhan", "Rekha Bhatia", "Vikas Khanna", "Meena Rawat", "Sanjay Tiwari", "Asha Saini",
    "Rohit Aggarwal", "Geeta Rani", "Manoj Mishra", "Shalini Goyal", "Ajay Thakur", "Nisha Sethi",
    "Harish Chandra", "Lata Joshi", "Pankaj Bhardwaj", "Komal Dhawan", "Tarun Bedi",
]
# A few regulars who habitually buy on udhaar and are slow to pay
SLOW_PAYERS = {"Verma ji", "Rakesh Kumar", "Ramesh Yadav", "Deepak Chauhan", "Ajay Thakur"}

DIWALI = date(2026, 11, 8)


def generate(end: date | None = None, days: int = 183, seed: int = 7) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    end = end or today_ist()
    start = end - timedelta(days=days - 1)
    rows = []
    bill_no = 1000
    weights = np.array([i[5] for i in ITEMS], dtype=float)

    for d in range(days):
        day = start + timedelta(days=d)
        weekday = day.weekday()
        festive = max(0.0, 1 - abs((day - DIWALI).days) / 12)  # 0..1 around Diwali
        base = 46 + 6 * (d / days)                              # slow growth over 6 months
        bills_today = int(rng.poisson(base * (1.25 if weekday >= 5 else 1.0) * (1 + 0.8 * festive)))

        w = weights.copy()
        if festive > 0:
            w[-2:] = 6 * festive                  # festive items only sell near Diwali
            w[8] *= 1 + 2 * festive               # ghee demand jumps
        if d > days - 45:
            w[36] = 0                             # muesli has stopped selling
        p = w / w.sum()

        for _ in range(bills_today):
            bill_no += 1
            is_regular = rng.random() < 0.55
            customer = rng.choice(REGULARS) if is_regular else "Walk-in"
            if is_regular and rng.random() < (0.3 if customer in SLOW_PAYERS else 0.12):
                mode = "Udhaar"
            else:
                mode = "UPI" if rng.random() < 0.62 else "Cash"
            n_items = int(rng.integers(1, 6))
            picks = rng.choice(len(ITEMS), size=n_items, replace=False, p=p)
            for idx in picks:
                name, cat, unit, rate, _, _ = ITEMS[idx]
                qty = int(rng.choice([1, 1, 1, 2, 2, 3]))
                rows.append([day, f"B{bill_no}", customer, name, cat, qty, unit, rate, qty * rate, mode])

    sales = pd.DataFrame(rows, columns=[
        "date", "bill_no", "customer", "item", "category", "quantity", "unit", "rate", "amount", "payment_mode",
    ])

    # Udhaar status: older dues are mostly settled, slow payers still owe.
    age = (pd.Timestamp(end) - pd.to_datetime(sales["date"])).dt.days
    is_udhaar = sales["payment_mode"] == "Udhaar"
    slow = sales["customer"].isin(SLOW_PAYERS)
    paid_prob = np.where(slow, np.clip(age / 50, 0, 0.9), np.clip(age / 25, 0, 0.97))
    paid = rng.random(len(sales)) < paid_prob
    sales["credit_status"] = np.where(is_udhaar, np.where(paid, "Paid", "Pending"), "")
    sales["date"] = pd.to_datetime(sales["date"])

    # Stock register: most items comfortable, a few running low.
    last30 = sales[sales["date"] > pd.Timestamp(end) - pd.Timedelta(days=30)]
    daily = last30.groupby("item")["quantity"].sum() / 30
    low_stock = {"Amul Taaza Milk 1L", "Tata Salt 1kg", "Fortune Mustard Oil 1L", "Parle-G 250g", "Toor Dal 1kg"}
    stock_rows = []
    for name, cat, unit, rate, cost, _ in ITEMS:
        per_day = float(daily.get(name, 0))
        if name in low_stock:
            stock = max(2, int(per_day * rng.uniform(1.5, 4)))
        elif per_day == 0:
            stock = int(rng.integers(8, 25))       # stuck stock
        else:
            stock = int(per_day * rng.uniform(12, 30))
        reorder = max(5, int(per_day * 7))
        stock_rows.append([name, cat, unit, stock, reorder, cost, rate])
    stock_df = pd.DataFrame(stock_rows, columns=[
        "item", "category", "unit", "current_stock", "reorder_level", "cost_price", "selling_price",
    ])
    return sales, stock_df
