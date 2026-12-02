"""Automatic business insights, computed with plain pandas (no AI needed).

Works on any sales sheet whose columns we can recognise; sections that need a
missing column are skipped and listed in `missing` so the UI can explain why.
"""
from __future__ import annotations

import pandas as pd

from .datastore import detect_roles


def _num(x) -> float:
    return float(round(x, 2)) if pd.notna(x) else 0.0


def sales_insights(sales: pd.DataFrame, stock: pd.DataFrame | None = None) -> dict:
    roles = detect_roles(list(sales.columns))
    if "amount" not in roles and "amount" in sales.columns:
        roles["amount"] = "amount"
    out: dict = {"missing": [], "roles": roles}

    date_col, amt_col = roles.get("date"), roles.get("amount")
    if not date_col or not amt_col:
        out["missing"].append("A date column and an amount (or quantity + rate) column are needed for the dashboard.")
        return out

    df = sales.dropna(subset=[date_col]).copy()
    df[date_col] = pd.to_datetime(df[date_col])
    df[amt_col] = pd.to_numeric(df[amt_col], errors="coerce").fillna(0)
    if df.empty:
        out["missing"].append("No rows with valid dates were found.")
        return out

    end = df[date_col].max().normalize()
    last30 = df[df[date_col] > end - pd.Timedelta(days=30)]
    prev30 = df[(df[date_col] <= end - pd.Timedelta(days=30)) & (df[date_col] > end - pd.Timedelta(days=60))]
    bill_col = "bill_no" if "bill_no" in df.columns else None

    total30, totalprev = last30[amt_col].sum(), prev30[amt_col].sum()
    bills30 = last30[bill_col].nunique() if bill_col else len(last30)
    kpis = {
        "period_end": end.date().isoformat(),
        "sales_30d": _num(total30),
        "sales_change_pct": _num((total30 - totalprev) / totalprev * 100) if totalprev else None,
        "bills_30d": int(bills30),
        "avg_bill_30d": _num(total30 / bills30) if bills30 else 0.0,
        "total_sales": _num(df[amt_col].sum()),
        "days_covered": int((end - df[date_col].min().normalize()).days + 1),
    }

    # Sales trend: daily for short data, weekly for longer
    freq = "D" if kpis["days_covered"] <= 45 else "W-MON"
    trend = df.set_index(date_col)[amt_col].resample(freq, label="left", closed="left").sum().reset_index()
    if freq != "D" and len(trend) > 3:
        # Drop partial weeks at either end so the chart doesn't show a fake dip
        start = df[date_col].min().normalize()
        if trend.iloc[0, 0] < start:
            trend = trend.iloc[1:]
        if trend.iloc[-1, 0] + pd.Timedelta(days=6) > end:
            trend = trend.iloc[:-1]
    out["sales_trend"] = [{"date": d.date().isoformat(), "amount": _num(a)} for d, a in trend.itertuples(index=False)]
    out["trend_freq"] = "daily" if freq == "D" else "weekly"

    # Day-of-week pattern
    by_dow = df.groupby(df[date_col].dt.day_name())[amt_col].sum() / max(1, kpis["days_covered"] / 7)
    order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    out["by_weekday"] = [{"day": d[:3], "amount": _num(by_dow.get(d, 0))} for d in order]

    item_col = roles.get("item")
    if item_col:
        top = last30.groupby(item_col)[amt_col].sum().sort_values(ascending=False).head(8)
        out["top_items"] = [{"item": str(k), "amount": _num(v)} for k, v in top.items()]
    else:
        out["missing"].append("Add an item/product column to see top-selling items and stock alerts.")

    cat_col = roles.get("category")
    if cat_col:
        cats = last30.groupby(cat_col)[amt_col].sum().sort_values(ascending=False)
        out["categories"] = [{"category": str(k), "amount": _num(v)} for k, v in cats.items()]

    pay_col = roles.get("payment_mode")
    if pay_col:
        pay = last30.groupby(pay_col)[amt_col].sum().sort_values(ascending=False)
        out["payment_split"] = [{"mode": str(k), "amount": _num(v)} for k, v in pay.items()]

    # Pending udhaar (credit)
    cust_col, status_col = roles.get("customer"), roles.get("credit_status")
    if cust_col and pay_col:
        credit = df[df[pay_col].astype(str).str.lower().isin({"udhaar", "udhar", "credit", "due"})]
        if status_col:
            credit = credit[credit[status_col].astype(str).str.lower().isin({"pending", "unpaid", "due"})]
        if not credit.empty:
            g = credit.groupby(cust_col).agg(amount=(amt_col, "sum"), oldest=(date_col, "min"), bills=(amt_col, "size"))
            g = g.sort_values("amount", ascending=False)
            kpis["pending_udhaar"] = _num(g["amount"].sum())
            kpis["udhaar_customers"] = int(len(g))
            out["pending_udhaar"] = [
                {
                    "customer": str(c),
                    "amount": _num(r.amount),
                    "oldest_date": r.oldest.date().isoformat(),
                    "days_pending": int((end - r.oldest.normalize()).days),
                }
                for c, r in g.head(10).iterrows()
            ]

    # Stock: reorder alerts and dead stock
    if stock is not None and item_col:
        s_roles = detect_roles(list(stock.columns))
        s_item, s_stock = s_roles.get("item"), s_roles.get("current_stock")
        qty_col = roles.get("quantity")
        if s_item and s_stock:
            sold = last30.groupby(item_col)[qty_col].sum() if qty_col else last30.groupby(item_col).size()
            per_day = sold / 30
            alerts, dead = [], []
            cost_col = s_roles.get("cost_price")
            for _, r in stock.iterrows():
                name, qty = r[s_item], float(r[s_stock] or 0)
                rate = float(per_day.get(name, 0))
                if rate > 0:
                    days_left = qty / rate
                    if days_left <= 7:
                        alerts.append({
                            "item": name,
                            "in_stock": int(qty),
                            "daily_sales": round(rate, 1),
                            "days_left": round(days_left, 1),
                            "suggested_order": int(max(0, rate * 21 - qty)),
                        })
                elif qty > 0:
                    dead.append({
                        "item": name,
                        "in_stock": int(qty),
                        "blocked_value": _num(qty * float(r[cost_col])) if cost_col else None,
                    })
            out["reorder_alerts"] = sorted(alerts, key=lambda a: a["days_left"])
            out["dead_stock"] = sorted(dead, key=lambda a: -(a["blocked_value"] or 0))

    out["kpis"] = kpis
    return out
