from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import httpx

from app.config import settings
from app.services.investigation import diagnostics, generate


def test_graph_consumes_mcp_and_limits_data(monkeypatch):
    monkeypatch.setattr(settings, "OTLP_URL", "http://localhost:4318")
    monkeypatch.setattr(settings, "REDIS_URL", "")
    incident = SimpleNamespace(id=uuid4(), check_id=uuid4(), started_at=datetime.now(UTC),
                               evidence=[{}, {"trace_id": "a" * 32}])

    async def get(self, url, params):
        if "9090" in url:
            assert str(incident.check_id) in params["query"]
            body = {"data": {"result": [{"value": [0, "2"]}]}}
        elif "3100" in url:
            assert str(incident.check_id) in params["query"]
            body = {"data": {"result": [{"values": [["1", "private text"]]}]}}
        else:
            assert url.endswith("a" * 32)
            body = {"batches": [{"scopeSpans": [{"spans": [{"status": {"code": 2}}]}]}]}
        return httpx.Response(200, request=httpx.Request("GET", url), json=body)

    monkeypatch.setattr(httpx.AsyncClient, "get", get)
    signals = diagnostics(incident)["signals"]
    assert signals["metrics"].endswith("2.0")
    assert signals["logs"].endswith(": 1")
    assert "private text" not in str(signals)
    assert signals["traces"] == "Spans: 1, failed: 1"


def test_responses_api(monkeypatch):
    monkeypatch.setattr(settings, "OPENAI_MODEL", "test-model")
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "test-key")

    def post(url, **options):
        assert url == "https://api.openai.com/v1/responses"
        assert options["headers"]["Authorization"] == "Bearer test-key"
        assert options["json"]["store"] is False
        assert "sensitive" not in options["json"]["input"]
        body = {"status": "completed", "output": [{"content": [{"type": "output_text", "text": "Inspect logs"}]}]}
        return httpx.Response(200, request=httpx.Request("POST", url), json=body)

    monkeypatch.setattr(httpx, "post", post)
    assert generate([{"error": "HTTP 503", "ms": 20, "id": "sensitive"}]*2, {}) == "Inspect logs"


def test_slow_probe(db, monkeypatch):
    from app.services import monitoring
    from app.models import Application, MonitoringCheck, MonitoringResult, Organization, Incident
    from app.workflows import pending
    from sqlalchemy import select

    org = Organization(name="slow")
    db.add(org)
    db.flush()
    app = Application(name="slow", organization_id=org.id, base_url="http://localhost")
    db.add(app)
    db.flush()
    check = MonitoringCheck(application_id=app.id)
    db.add(check)
    db.flush()
    monkeypatch.setattr(settings, "MONITOR_TARGETS", "http://localhost/health")
    monkeypatch.setattr(settings, "LATENCY_LIMIT_MS", 100)
    monkeypatch.setattr(monitoring, "probe", lambda *a: MonitoringResult(
        status_code=200, is_healthy=True, response_time_ms=110))
    for _ in range(2):
        monitoring.run_check(db, check, app)
    incident = db.scalar(select(Incident).where(Incident.check_id == check.id))
    assert incident.evidence[1]["error"] == "Latency threshold exceeded"
    assert isinstance(pending(), list)


def test_portal_rules(monkeypatch):
    from app.services.rules import portal_rule
    monkeypatch.setattr(settings, "OTLP_URL", "local")
    monkeypatch.setattr(settings, "LATENCY_LIMIT_MS", 2000)
    monkeypatch.setattr(settings, "ERROR_LIMIT_PERCENT", 5)
    rows = [{"metric": {"outcome": "failure"}, "value": [0, "2"]},
            {"metric": {"outcome": "success"}, "value": [0, "18"]}]

    def query(client, url, params):
        result = [{"value": [0, "2500"]}] if "histogram" in params["query"] else rows
        return httpx.Response(200, request=httpx.Request("GET", url), json={"data": {"result": result}})

    monkeypatch.setattr(httpx.Client, "get", query)
    assert portal_rule("https://other.example/health") is None
    assert "10.0%" in portal_rule(settings.PORTAL_HEALTH_URL)
    rows[1]["value"][1] = "98"
    assert "2500 ms" in portal_rule(settings.PORTAL_HEALTH_URL)
    rows.clear()
    assert portal_rule(settings.PORTAL_HEALTH_URL) is None


def test_local_ollama(monkeypatch):
    monkeypatch.setattr(settings, "OLLAMA_URL", "http://ollama:11434/")
    monkeypatch.setattr(settings, "OLLAMA_MODEL", "local-test")

    def post(url, **kwargs):
        assert url == "http://ollama:11434/api/generate"
        assert kwargs["json"]["model"] == "local-test"
        assert kwargs["json"]["keep_alive"] == 0
        assert "headers" not in kwargs
        return httpx.Response(200, request=httpx.Request("POST", url), json={"response": '{"cause":"connection"}'})

    monkeypatch.setattr(httpx, "post", post)
    assert generate([{"error": "503", "ms": 12}] * 2, {}).startswith("Cause unconfirmed")


def test_portal_logs_require_matching_trace_and_fixed_category(monkeypatch):
    import json
    monkeypatch.setattr(settings, "OTLP_URL", "local")
    trace_id = "a" * 32
    incident = SimpleNamespace(id=uuid4(), check_id=uuid4(), target=settings.PORTAL_HEALTH_URL,
                               started_at=datetime.now(UTC), evidence=[{}, {"trace_id": trace_id}])
    rows = []

    async def get(self, url, params):
        if "exam-portal" in params.get("query", ""):
            assert trace_id in params["query"]
            result = [{"values": rows}]
        else:
            result = []
        return httpx.Response(200, request=httpx.Request("GET", url),
                              json={"data": {"result": result}, "batches": []})

    monkeypatch.setattr(httpx.AsyncClient, "get", get)
    event = dict(trace_id=trace_id, monitor="health", source="exam-portal", outcome="failure",
                 error_type="sqlite_connection", message="private text")
    rows.extend([["1", "private text"], ["2", json.dumps(dict(event, trace_id="b"*32))],
                 ["3", json.dumps(dict(event, error_type="private text"))]])
    assert diagnostics(incident)["signals"]["application"] == "No matching portal error recorded"
    rows.append(["4", json.dumps(event)])
    signals = diagnostics(incident)["signals"]
    assert "SQLite database connection" in signals["application"]
    assert "private text" not in str(signals)
    incident.target = "http://other/health"
    assert "application" not in diagnostics(incident)["signals"]
