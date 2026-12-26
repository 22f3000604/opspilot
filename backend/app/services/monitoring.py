from datetime import UTC, datetime, timedelta
from time import monotonic

import httpx
from app.telemetry import observed
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
from sqlalchemy import select

from app.config import settings
from app.services.rules import portal_rule
from app.models import Incident, MonitoringResult as Result


def target(application, check):
    return application.base_url.rstrip("/") + check.endpoint


def allowed(url):
    return url in {item.strip() for item in settings.MONITOR_TARGETS.split(",")}


def recent(db, check, limit=10):
    return db.scalars(select(Result).where(Result.check_id == check.id)
                      .order_by(Result.checked_at.desc()).limit(limit)).all()


def probe(url, timeout, expected):
    start = monotonic()
    code = error = None
    try:
        headers = {}
        if settings.OTLP_URL:
            TraceContextTextMapPropagator().inject(headers)
        with httpx.stream("GET", url, headers=headers, timeout=timeout, follow_redirects=False, trust_env=False) as response:
            code = response.status_code
            if code != expected:
                error = f"Expected HTTP {expected}, received {code}"
    except httpx.TimeoutException:
        error = "Request timed out"
    except httpx.HTTPError:
        error = "Connection failed"
    return Result(status_code=code, is_healthy=error is None, error_message=error,
                  response_time_ms=round(1000 * (monotonic() - start), 1))


def run_check(db, check, application, scheduled=False):
    """Caller holds the check lock until the result and incident commit together."""
    url = target(application, check)
    if not (application.is_active and check.is_enabled and allowed(url)):
        return None
    previous = recent(db, check, 1)
    if scheduled and previous:
        due = previous[0].checked_at.replace(tzinfo=UTC) + timedelta(seconds=check.interval_seconds)
        if due > datetime.now(UTC):
            return None
    with observed(settings.OTLP_URL, "opspilot", str(check.id)) as event:
        result = probe(url, check.timeout_seconds, check.expected_status)
        if result.is_healthy and result.response_time_ms > settings.LATENCY_LIMIT_MS:
            result.is_healthy = False
            result.error_message = "Latency threshold exceeded"
        rule = portal_rule(url) if result.is_healthy else None
        if rule and rule != "unknown":
            result.is_healthy = False
            result.error_message = rule
        event.update(ok=result.is_healthy, ms=result.response_time_ms, code=result.status_code or 0)
    result.check_id = check.id
    result.checked_at = datetime.now(UTC)
    db.add(result)
    db.flush()
    active = db.scalar(select(Incident).where(
        Incident.check_id == check.id, Incident.resolved_at.is_(None)).with_for_update())
    if result.is_healthy:
        if active and not (rule == "unknown" and any(
                item["error"].startswith("Portal ") for item in active.evidence)):
            active.resolved_at = result.checked_at
    elif not active and previous and not previous[0].is_healthy:
        advice = "Verify the service is listening and inspect network connectivity."
        if result.error_message.startswith("Portal 5xx"):
            advice = "Inspect failing portal routes and recent server changes."
        elif result.error_message == "Latency threshold exceeded" or result.error_message.startswith("Portal p95"):
            advice = "Inspect slow spans and database query latency."
        elif result.status_code:
            advice = ("Inspect server logs and dependency health before retrying."
                      if result.status_code >= 500 else "Verify the path, access policy and expected status.")
        elif result.error_message == "Request timed out":
            advice = "Inspect slow requests and dependency latency."
        evidence = [dict(id=str(r.id), at=r.checked_at.isoformat(), error=r.error_message,
                         ms=r.response_time_ms) for r in [previous[0], result]]
        if event.get("trace_id"):
            evidence[-1]["trace_id"] = event["trace_id"]
        db.add(Incident(check_id=check.id, target=url, started_at=result.checked_at,
                        evidence=evidence, recommendation=advice))
    db.commit()
    return result
