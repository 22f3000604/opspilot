from fastapi.testclient import TestClient
from app.database import get_db
from app.main import app
from app.config import settings
from app.models import MonitoringResult
from app.services import monitoring
from test_applications import account, URL, DATA


def test_incident_lifecycle(db, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: db)
    monkeypatch.setattr(settings, "MONITOR_TARGETS", DATA["base_url"] + "/health")
    org, owner = account(db)
    _, outsider = account(db)
    _, member = account(db, org, "member")
    client = TestClient(app, headers=owner)
    key = client.post(URL, json=DATA).json()["id"]
    monitors = "/api/v1/monitors"
    incidents = "/api/v1/incidents"
    payload = {"application_id": key}
    assert client.post(monitors, json=payload, headers=member).status_code == 403
    assert client.post(monitors, json=payload | {"endpoint": "/unsafe"}).status_code == 422
    path = monitors + "/" + client.post(monitors, json=payload).json()["id"]
    assert client.get(monitors, headers=outsider).json() == []
    assert client.post(path + "/run", headers=outsider).status_code == 404
    responses = iter([503, 503, 503, 200, 503, 503])

    def fake(*args):
        code = next(responses)
        return MonitoringResult(status_code=code, is_healthy=code == 200, response_time_ms=12,
                                error_message="Unavailable" if code == 503 else None)

    monkeypatch.setattr(monitoring, "probe", fake)
    assert client.post(path + "/run").json()["status_code"] == 503
    assert client.get(incidents).json() == []
    for _ in range(2):
        assert client.post(path + "/run").is_success
    incident, = client.get(incidents).json()
    assert len(incident["evidence"]) == 2
    import httpx
    monkeypatch.setattr(settings, "OLLAMA_MODEL", "test")
    def generate(url, **options):
        assert "Unavailable" in options["json"]["prompt"]
        assert DATA["base_url"] not in options["json"]["prompt"]
        return httpx.Response(200, request=httpx.Request("POST", url), json={"response": "Check logs"})
    monkeypatch.setattr(httpx, "post", generate)
    investigate = incidents + "/" + incident["id"] + "/investigate"
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "fake")
    monkeypatch.setattr(settings, "OPENAI_MODEL", "test")
    assert client.post(investigate).status_code == 403
    monkeypatch.setattr(settings, "OPENAI_MODEL", "")
    assert client.post(investigate).json()["analysis"] == "Check logs"
    assert client.get(incidents, headers=outsider).json() == []
    review = incidents + "/" + incident["id"] + "/review/"
    assert client.post(review + "approved", headers=member).status_code == 403
    assert client.post(review + "approved").json()["dry_run"]
    assert client.post(review + "rejected").status_code == 409
    assert client.post(path + "/run").json()["is_healthy"]
    assert client.get(incidents).json()[0]["resolved_at"]
    for _ in range(2):
        client.post(path + "/run")
    assert len(client.get(incidents).json()) == 2
    assert client.patch(path, json={"is_enabled": False}).is_success
    assert client.post(path + "/run").status_code == 409
    assert client.delete(path).status_code == 204
