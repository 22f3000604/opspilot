from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.api.routes.applications import CurrentUser, Database, require_manager
from app.config import settings
from app.services.investigation import cloud, diagnostics
from app.models import Application, Incident, MonitoringCheck as Check
from app.services import monitoring as service, recovery

router = APIRouter(tags=["Monitoring"])
admin = [Depends(require_manager)]


class Monitor(BaseModel):
    model_config = ConfigDict(extra="forbid")
    application_id: UUID
    endpoint: str = Field("/health", pattern=r"^/[a-zA-Z0-9_/-]*$", max_length=500)
    interval_seconds: int = Field(30, ge=5, le=86400)
    timeout_seconds: int = Field(5, ge=1, le=15)
    expected_status: int = Field(200, ge=100, le=599)


class Toggle(BaseModel):
    is_enabled: bool


def scoped(model, user):
    query = select(model)
    if model is Incident:
        query = query.join(Check)
    return query.join(Application).where(Application.organization_id == user.organization_id)


def locked(db, user, model, key):
    row = db.scalar(scoped(model, user).where(model.id == key).with_for_update(of=model))
    if not row:
        raise HTTPException(404, "Record unavailable")
    return row


@router.post("/monitors", dependencies=admin, status_code=201)
def create(data: Monitor, db: Database, user: CurrentUser):
    app = db.scalar(select(Application).where(
        Application.id == data.application_id, Application.organization_id == user.organization_id
    ).with_for_update())
    if not app:
        raise HTTPException(404, "Application unavailable")
    check = Check(**data.model_dump())
    if not service.allowed(service.target(app, check)):
        raise HTTPException(422, "Add this exact health URL to MONITOR_TARGETS and restart API and worker.")
    if db.scalar(select(Check.id).where(Check.application_id == app.id, Check.endpoint == data.endpoint)):
        raise HTTPException(409, "This path already has a monitor.")
    db.add(check)
    db.commit()
    db.refresh(check)
    return check


@router.get("/monitoring-info")
def info(user: CurrentUser):
    from app.database import engine
    enabled = settings.OPENAI_USER_ID == str(user.id) if cloud() else bool(settings.OLLAMA_MODEL)
    return {"demo": engine.dialect.name == "sqlite", "ai": enabled, "cloud": cloud()}


@router.get("/monitors")
def monitors(db: Database, user: CurrentUser):
    rows = db.scalars(scoped(Check, user).order_by(Check.created_at.desc())).all()
    return [dict(check=row, sandbox=recovery.eligible(row, db.get(Application, row.application_id), user),
                 results=service.recent(db, row),
                 allowed=service.allowed(service.target(db.get(Application, row.application_id), row)))
            for row in rows]


@router.patch("/monitors/{key}", dependencies=admin)
def toggle(key: UUID, data: Toggle, db: Database, user: CurrentUser):
    check = locked(db, user, Check, key)
    check.is_enabled = data.is_enabled
    db.commit()
    return data


@router.delete("/monitors/{key}", dependencies=admin, status_code=204)
def delete(key: UUID, db: Database, user: CurrentUser):
    db.delete(locked(db, user, Check, key))
    db.commit()


@router.post("/monitors/{key}/run", dependencies=admin)
def run(key: UUID, db: Database, user: CurrentUser):
    check = locked(db, user, Check, key)
    result = service.run_check(db, check, db.get(Application, check.application_id))
    if result is None:
        raise HTTPException(409, "Monitor disabled or target unavailable")
    db.refresh(result)
    return result


@router.post("/monitors/{key}/simulate", dependencies=admin)
def simulate(key: UUID, db: Database, user: CurrentUser):
    check = locked(db, user, Check, key)
    app = db.get(Application, check.application_id)
    if not recovery.eligible(check, app, user):
        raise HTTPException(403, "Sandbox control unavailable")
    last = service.recent(db, check, 1)
    if not last or not last[0].is_healthy or db.scalar(select(Incident.id).where(
            Incident.check_id == key, Incident.resolved_at.is_(None))):
        raise HTTPException(409, "Wait for a healthy check before testing.")
    try:
        with recovery.MARKER.open("x") as marker:
            marker.write(str(key))
    except FileExistsError:
        raise HTTPException(409, "A simulation is already running.")
    service.run_check(db, check, app)
    return {"simulated": True}


@router.get("/incidents")
def incidents(db: Database, user: CurrentUser):
    rows = db.scalars(scoped(Incident, user).order_by(
        Incident.resolved_at.is_not(None), Incident.started_at.desc())).all()
    for row in rows:
        if not row.resolved_at and recovery.authorized(user):
            check = db.get(Check, row.check_id)
            app = db.get(Application, check.application_id)
            row.simulated = recovery.eligible(check, app, user) and recovery.matches(check, row)
            row.can_restore = not row.decision and recovery.ready(row, check, app, user)
    return rows


@router.post("/incidents/{key}/investigate", dependencies=admin)
def investigate(key: UUID, db: Database, user: CurrentUser):
    incident = locked(db, user, Incident, key)
    if incident.analysis:
        return incident
    if cloud() and settings.OPENAI_USER_ID != str(user.id):
        raise HTTPException(403, "This account is not enabled for paid analysis.")
    if not (settings.OLLAMA_MODEL or cloud()):
        raise HTTPException(503, "Configure an AI provider first.")
    try:
        result = diagnostics(incident, analyze=True)
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(503, "AI unavailable. Probe evidence is still available.")
    incident.analysis = result["report"]
    incident.evidence = [incident.evidence[0], dict(incident.evidence[1], signals=result["signals"])]
    db.commit()
    db.refresh(incident)
    return incident


@router.post("/incidents/{key}/reset", dependencies=admin)
def reset(key: UUID, db: Database, user: CurrentUser):
    incident = locked(db, user, Incident, key)
    check = db.get(Check, incident.check_id)
    if (incident.resolved_at or incident.decision != "rejected"
            or not recovery.eligible(check, db.get(Application, check.application_id), user)
            or not recovery.matches(check, incident)):
        raise HTTPException(409, "Manual reset unavailable")
    recovery.MARKER.unlink()
    recovery.record(incident, "manual")
    db.commit()
    return {"recovery": "manual"}


@router.post("/incidents/{key}/restore", dependencies=admin, status_code=202)
def restore(key: UUID, db: Database, user: CurrentUser):
    incident = locked(db, user, Incident, key)
    check = db.get(Check, incident.check_id)
    if incident.decision or not recovery.ready(incident, check, db.get(Application, check.application_id), user):
        raise HTTPException(409, "This incident has no eligible sandbox recovery.")
    incident.decision = "approved"
    incident.reviewer = user.id
    incident.reviewed_at = datetime.now(UTC)
    recovery.record(incident, "queued")
    db.commit()
    return {"recovery": "queued"}


@router.post("/incidents/{key}/review/{decision}", dependencies=admin)
def review(key: UUID, decision: Literal["approved", "rejected"], db: Database, user: CurrentUser):
    incident = locked(db, user, Incident, key)
    if incident.resolved_at or incident.decision:
        raise HTTPException(409, "Incident already resolved or reviewed")
    incident.decision = decision
    incident.reviewer = user.id
    incident.reviewed_at = datetime.now(UTC)
    db.commit()
    return {"decision": decision, "dry_run": True}


@router.post("/incidents/{key}/diagnostics", dependencies=admin)
def refresh(key: UUID, db: Database, user: CurrentUser):
    incident = locked(db, user, Incident, key)
    signals = diagnostics(incident)["signals"]
    incident.evidence = [incident.evidence[0], dict(incident.evidence[1], signals=signals)]
    db.commit()
    return signals
