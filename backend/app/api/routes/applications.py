from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database import get_db
from app.models.application import Application
from app.models.user import User
from app.schemas.application import ApplicationCreate, ApplicationResponse, ApplicationUpdate
from app.services import application_service as service

router = APIRouter(prefix="/applications", tags=["Applications"])
Database = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


def require_manager(user: CurrentUser) -> User:
    if user.role not in {"admin", "super_admin"}:
        raise HTTPException(403, "Organization administrator required")
    return user


def get_owned_application(application_id: UUID, db: Database, user: CurrentUser):
    application = service.find_application(db, user, application_id)
    if application is None:
        raise HTTPException(404, "Application not found")
    return application


OwnedApplication = Annotated[Application, Depends(get_owned_application)]


@router.post("", response_model=ApplicationResponse, status_code=status.HTTP_201_CREATED)
def register_application(data: ApplicationCreate, db: Database, user: User = Depends(require_manager)):
    return service.create_application(db, data, user)


@router.get("", response_model=list[ApplicationResponse])
def get_applications(db: Database, user: CurrentUser):
    return service.list_applications(db, user)


@router.get("/{application_id}", response_model=ApplicationResponse)
def get_application(application: OwnedApplication):
    return application


@router.patch("/{application_id}", response_model=ApplicationResponse, dependencies=[Depends(require_manager)])
def edit_application(data: ApplicationUpdate, db: Database, application: OwnedApplication):
    return service.update_application(db, application, data)


@router.delete("/{application_id}", status_code=204, dependencies=[Depends(require_manager)])
def remove_application(db: Database, application: OwnedApplication):
    service.delete_application(db, application)
