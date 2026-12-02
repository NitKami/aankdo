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
