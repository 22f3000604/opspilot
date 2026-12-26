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
        return httpx.Response(200, request=httpx.Request("POST", url), json={"response": '{"cause":"connection"}'})
    monkeypatch.setattr(httpx, "post", generate)
    investigate = incidents + "/" + incident["id"] + "/investigate"
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "fake")
    monkeypatch.setattr(settings, "OPENAI_MODEL", "test")
    assert client.post(investigate).status_code == 403
    monkeypatch.setattr(settings, "OPENAI_MODEL", "")
    assert client.post(investigate).json()["analysis"].startswith("Cause unconfirmed")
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


def test_controlled_restore(db, monkeypatch, tmp_path):
    from app.services import recovery
    from app.models import Incident, User
    from app.workflows import queued
    from sqlalchemy import select
    from uuid import UUID

    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: db)
    url = DATA["base_url"] + "/health"
    monkeypatch.setattr(settings, "MONITOR_TARGETS", url)
    monkeypatch.setattr(settings, "PORTAL_HEALTH_URL", url)
    monkeypatch.setattr(recovery, "MARKER", tmp_path / "offline")
    org, owner = account(db)
    operator = db.scalar(select(User).where(User.organization_id == org.id))
    monkeypatch.setattr(settings, "SANDBOX_ADMIN_ID", str(operator.id))
    _, other = account(db, org)
    _, outsider = account(db)
    client = TestClient(app, headers=owner)
    app_id = client.post(URL, json=DATA).json()["id"]
    monitors = "/api/v1/monitors"
    check = client.post(monitors, json={"application_id": app_id}).json()["id"]
    path = monitors + "/" + check

    def probe(*args):
        down = recovery.MARKER.exists()
        return MonitoringResult(status_code=503 if down else 200, is_healthy=not down,
                                response_time_ms=10, error_message="503" if down else None)

    monkeypatch.setattr(monitoring, "probe", probe)
    client.post(path + "/run")
    assert client.post(path + "/simulate", headers=other).status_code == 403
    for mode in ("approve", "reject", "changed"):
        assert client.post(path + "/simulate").is_success
        client.post(path + "/run")
        listing = "/api/v1/incidents"
        row = client.get(listing).json()[0]
        key = UUID(row["id"])
        incident = db.get(Incident, key)
        url = listing + "/" + str(key)
        assert client.post(url + "/restore").status_code == 409
        incident.evidence = [incident.evidence[0], dict(incident.evidence[1], signals={"application": recovery.CONNECTION})]
        db.commit()
        assert client.get(listing).json()[0]["can_restore"]
        assert client.post(url + "/restore", headers=other).status_code == 409
        assert client.post(url + "/restore", headers=outsider).status_code == 404
        if mode == "reject":
            assert client.post(url + "/review/rejected").is_success
            recovery.execute(db, key)
            assert recovery.MARKER.exists()
            assert client.post(url + "/reset").is_success
        else:
            assert client.post(url + "/restore").status_code == 202
            assert client.post(url + "/restore").status_code == 409
            assert recovery.MARKER.exists()
            assert isinstance(queued(), list)
            if mode == "changed":
                recovery.MARKER.write_text("another monitor")
            recovery.execute(db, key)
            recovery.execute(db, key)
            if mode == "changed":
                assert recovery.MARKER.read_text() == "another monitor"
                recovery.MARKER.unlink()
        assert not recovery.MARKER.exists()
        assert client.post(path + "/run").json()["is_healthy"]
        assert client.get(listing).json()[0]["resolved_at"]
