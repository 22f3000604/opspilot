"""The sandbox worker can remove only the marker created for this monitor."""
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select

from app.config import settings
from app.models import Application, Incident, MonitoringCheck, User
from app.services import monitoring

MARKER = Path("/sandbox/offline")
CONNECTION = "Portal could not open its SQLite database connection."


def authorized(user):
    return bool(user and user.is_active and user.role in {"admin", "super_admin"}
                and settings.SANDBOX_ADMIN_ID == str(user.id))


def eligible(check, app, user):
    return (authorized(user) and app.organization_id == user.organization_id
            and app.is_active and check.is_enabled and check.expected_status == 200
            and monitoring.target(app, check) == settings.PORTAL_HEALTH_URL
            and monitoring.allowed(settings.PORTAL_HEALTH_URL))


def matches(check, incident):
    try:
        with MARKER.open() as stream:
            created = datetime.fromtimestamp(MARKER.stat().st_mtime, UTC)
            return (stream.read(64) == str(check.id)
                    and created <= incident.started_at.replace(tzinfo=UTC))
    except FileNotFoundError:
        return False


def ready(incident, check, app, user):
    return (not incident.resolved_at and incident.check_id == check.id
            and incident.target == settings.PORTAL_HEALTH_URL and eligible(check, app, user)
            and incident.evidence[-1].get("signals", {}).get("application") == CONNECTION
            and matches(check, incident))


def record(incident, state):
    incident.evidence = [incident.evidence[0], dict(incident.evidence[1], recovery=state,
                         action_at=datetime.now(UTC).isoformat())]


def execute(db, key):
    # Same lock order as run_check. Duplicate deliveries cannot repeat a completed action.
    check = db.scalar(select(MonitoringCheck).join(Incident).where(
        Incident.id == key).with_for_update(of=MonitoringCheck))
    if not check:
        return
    incident = db.get(Incident, key, with_for_update=True)
    if (not incident or incident.decision != "approved"
            or incident.evidence[-1].get("recovery") != "queued"):
        return
    app = db.get(Application, check.application_id)
    user = db.get(User, incident.reviewer)
    if not ready(incident, check, app, user):
        record(incident, "skipped")
        db.commit()
        return
    MARKER.unlink()
    record(incident, "applied")
    db.commit()
