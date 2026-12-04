from fastapi.testclient import TestClient

from app import agent
from app.main import app


def _client():
    c = TestClient(app)
    c.__enter__()
    return c


def test_demo_flow_and_dashboard():
    c = _client()
    r = c.post("/api/auth/demo")
    assert r.status_code == 200
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    ds = c.get("/api/datasets", headers=h).json()
    assert {d["kind"] for d in ds} == {"sales", "stock"}
    dash = c.get("/api/datasets/insights/dashboard", headers=h).json()
    assert dash["kpis"]["bills_30d"] > 0


def test_signup_upload_and_isolation():
    c = _client()
    r = c.post("/api/auth/signup", json={"name": "Asha", "email": "asha@example.com", "password": "secret123",
                                          "business_name": "Asha Gym", "business_type": "gym"})
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    csv = b"Date,Member,Fees,Payment Mode\n01-11-2026,Ravi,1500,UPI\n05-11-2026,Neha,1500,Udhaar\n"
    up = c.post("/api/datasets/upload", headers=h, files={"file": ("fees.csv", csv, "text/csv")})
    assert up.status_code == 200, up.text
    assert up.json()["kind"] == "sales"

    other = c.post("/api/auth/demo").json()["token"]
    resp = c.get(f"/api/datasets/{up.json()['id']}/preview", headers={"Authorization": f"Bearer {other}"})
    assert resp.status_code == 404  # users can't see each other's data


def test_requires_login():
    c = _client()
    assert c.get("/api/datasets").status_code == 401


def test_chat_with_mocked_ai(monkeypatch):
    c = _client()
    h = {"Authorization": f"Bearer {c.post('/api/auth/demo').json()['token']}"}
    monkeypatch.setattr(agent.llm, "generate_json", lambda *a, **k: {
        "code": "result = sales.groupby('category')['amount'].sum().sort_values(ascending=False)\n"
                "chart = {'type': 'bar', 'x': 'category', 'y': 'amount', 'title': 'Sales by category'}"})
    monkeypatch.setattr(agent.llm, "generate_text", lambda *a, **k: "Dairy sells the most.")
    r = c.post("/api/ai/chat", headers=h, json={"question": "Which category sells most?"})
    body = r.json()
    assert r.status_code == 200, body
    assert body["chart"]["type"] == "bar"
    assert body["table"]["columns"] == ["category", "amount"]


def test_chat_without_ai_key_gives_clear_error():
    c = _client()
    h = {"Authorization": f"Bearer {c.post('/api/auth/demo').json()['token']}"}
    r = c.post("/api/ai/chat", headers=h, json={"question": "hello"})
    assert r.status_code == 503


def test_every_demo_business_works():
    from app.demo_businesses import DEMOS
    c = _client()
    assert len(c.get("/api/auth/demos").json()) == len(DEMOS)
    for kind in DEMOS:
        r = c.post(f"/api/auth/demo?kind={kind}")
        assert r.status_code == 200, kind
        assert r.json()["user"]["business_type"] == kind
        h = {"Authorization": f"Bearer {r.json()['token']}"}
        dash = c.get("/api/datasets/insights/dashboard", headers=h).json()
        assert dash["kpis"]["sales_30d"] > 0, kind
        assert dash.get("top_items"), kind


def test_unknown_demo_rejected():
    assert _client().post("/api/auth/demo?kind=spaceship").status_code == 400


def test_deleting_dataset_removes_its_file():
    from app import storage
    from app.db import Dataset, SessionLocal
    c = _client()
    h = {"Authorization": f"Bearer {c.post('/api/auth/demo?kind=clinic').json()['token']}"}
    ds = c.get("/api/datasets", headers=h).json()[0]
    with SessionLocal() as db:
        key = db.get(Dataset, ds["id"]).path
    assert storage.read_bytes(key)
    assert c.delete(f"/api/datasets/{ds['id']}", headers=h).status_code == 200
    assert c.get("/api/datasets", headers=h).json() == []
    import pytest
    with pytest.raises(FileNotFoundError):
        storage.read_bytes(key)


def test_landing_preview_matches_demo_dashboard():
    """The example on the landing page must show the same numbers the demo shop answers with."""
    c = _client()
    preview = c.get("/api/auth/demos/preview").json()
    token = c.post("/api/auth/demo?kind=kirana").json()["token"]
    dash = c.get("/api/datasets/insights/dashboard", headers={"Authorization": f"Bearer {token}"}).json()
    top = dash["pending_udhaar"][0]
    assert preview["top_udhaar"]["customer"] == top["customer"]
    assert preview["top_udhaar"]["amount"] == top["amount"]
    assert preview["date"] == dash["kpis"]["period_end"]
    assert [a["suggested_order"] for a in preview["running_out"]] == [a["suggested_order"] for a in dash["reorder_alerts"][:2]]


def test_ledger_save_with_amounts_only():
    """Khata pages often have just an amount per line, with no quantity or rate."""
    c = _client()
    h = {"Authorization": f"Bearer {c.post('/api/auth/demo').json()['token']}"}
    rows = [{"item": "Atta", "amount": 285, "payment_mode": "Udhaar"}, {"item": "Dal", "customer": "Gupta ji", "amount": 168}]
    r = c.post("/api/ai/ledger/save", headers=h, json={"rows": rows})
    assert r.status_code == 200, r.text
    assert r.json()["added"] == 2
    assert c.get("/api/datasets/insights/dashboard", headers=h).status_code == 200


def test_ledger_save_new_user_fills_amount():
    c = _client()
    r = c.post("/api/auth/signup", json={"name": "Ravi", "email": "ravi@example.com", "password": "secret123",
                                          "business_name": "Ravi Store"})
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    r = c.post("/api/ai/ledger/save", headers=h, json={"rows": [{"item": "Salt", "quantity": 2, "rate": 28}]})
    assert r.status_code == 200, r.text
    dash = c.get("/api/datasets/insights/dashboard", headers=h).json()
    assert dash["kpis"]["total_sales"] == 56


def test_page_is_never_stale_but_assets_are_cached():
    """index.html must be rechecked on every visit; hashed assets can be cached forever."""
    c = _client()
    for path in ("/", "/app/ask"):
        r = c.get(path)
        assert r.status_code == 200 and r.headers["cache-control"] == "no-cache"
    r = c.get("/assets/index-abc123.js")
    assert r.status_code == 200 and "immutable" in r.headers["cache-control"]
    assert c.get("/assets/missing.js").status_code == 404
    assert c.get("/api/nope").status_code == 404
