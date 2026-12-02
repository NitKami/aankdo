import pandas as pd

from app import sample_data
from app.datastore import clean_dataframe, detect_kind
from app.insights import sales_insights


def test_sample_data_insights():
    sales, stock = sample_data.generate()
    r = sales_insights(sales, stock)
    assert r["kpis"]["sales_30d"] > 0
    assert r["pending_udhaar"], "demo shop should have pending udhaar"
    assert any(a["item"] == "Amul Taaza Milk 1L" for a in r["reorder_alerts"])
    assert any(d["item"] == "Kellogg's Muesli 500g" for d in r["dead_stock"])


def test_messy_column_names_are_recognised():
    raw = pd.DataFrame({
        "Bill Date": ["01/11/2026", "02/11/2026"],
        "Particulars": ["Sugar", "Tea"],
        "Qty": ["2", "1"],
        "Rate (Rs)": ["₹45", "₹1,200"],
    })
    raw.columns = ["Bill Date", "Particulars", "Qty", "Rate"]
    df = clean_dataframe(raw)
    assert detect_kind(list(df.columns)) == "sales"
    assert df["amount"].tolist() == [90, 1200]
    assert df["bill_date"].dt.month.tolist() == [11, 11]


def test_missing_columns_explained():
    r = sales_insights(pd.DataFrame({"x": [1, 2]}))
    assert r["missing"]
