from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_readiness():
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}

def test_root_distinguishes_browser_and_api(monkeypatch):
    monkeypatch.setattr("app.main.dashboard_enabled", True)
    response = client.get("/", headers={"Accept": "text/html"}, follow_redirects=False)
    assert response.headers["location"] == "/login"
    assert client.get("/").json() == {"message": "Welcome to OpsPilot"}
