from fastapi.testclient import TestClient

from trials_mcp.web import app

web = TestClient(app)


def test_health_reports_offline_mode():
    assert web.get("/api/health").json() == {"status": "ok", "mode": "offline sample data"}


def test_ask_returns_answer_and_steps():
    r = web.post("/api/ask", json={"question": "Breast cancer trials in Toronto"})
    assert r.status_code == 200
    body = r.json()
    assert body["citations"] == ["NCT99000008"]
    assert body["steps"][0]["tool"] == "search_trials"


def test_ask_by_link_matches_post():
    r = web.get("/api/ask", params={"question": "Breast cancer trials in Toronto"})
    assert r.status_code == 200
    assert r.json()["citations"] == ["NCT99000008"]


def test_ask_validates_input():
    assert web.post("/api/ask", json={"question": "x"}).status_code == 422
    assert web.get("/api/ask", params={"question": "x"}).status_code == 422


def test_page_is_served():
    r = web.get("/")
    assert r.status_code == 200 and "ClinicalTrials MCP agent" in r.text
