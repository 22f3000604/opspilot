from fastapi import HTTPException
from app.models.monitoring_check import MonitoringCheck
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.application import Application
from app.models.user import User
from app.schemas.application import ApplicationCreate, ApplicationUpdate


def create_application(
    db: Session,
    data: ApplicationCreate,
    current_user: User
) -> Application:

    application = Application(
        name=data.name,
        base_url=str(data.base_url),
        organization_id=current_user.organization_id
    )

    try:
        db.add(application)
        db.commit()
        db.refresh(application)

    except Exception:
        db.rollback()
        raise

    return application


def list_applications(db: Session, user: User):
    return db.scalars(
        select(Application)
        .where(Application.organization_id == user.organization_id)
        .order_by(Application.created_at.desc(), Application.id)
    ).all()


def find_application(db: Session, user: User, application_id: UUID) -> Application | None:
    return db.scalar(select(Application).where(
        Application.id == application_id,
        Application.organization_id == user.organization_id,
    ))


def update_application(db: Session, application: Application, data: ApplicationUpdate):
    if data.base_url and str(data.base_url) != application.base_url:
        db.refresh(application, with_for_update=True)
        if db.scalar(select(MonitoringCheck.id).where(MonitoringCheck.application_id == application.id)):
            raise HTTPException(409, "Register a separate application to monitor a different URL.")
    for key, value in data.model_dump(exclude_unset=True, mode="json").items():
        setattr(application, key, value)
    db.commit()
    db.refresh(application)
    return application


def delete_application(db: Session, application: Application):
    db.delete(application)
    db.commit()
