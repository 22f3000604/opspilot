from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database import get_db
from app.models.application import Application
from app.models.invitation import Invitation
from app.models.organization import Organization
from app.models.user import User

router = APIRouter(prefix="/admin", tags=["Administration"])


@router.get("/overview")
def overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role != "super_admin":
        raise HTTPException(status_code=403, detail="Platform administrator access required")

    organizations = db.execute(
        select(Organization.id, Organization.name, Organization.company_url, Organization.created_at)
        .order_by(Organization.name)
    ).mappings().all()
    members = db.execute(
        select(User.id, User.organization_id, User.name, User.email, User.role,
               User.is_active, User.created_at).order_by(User.name)
    ).mappings().all()
    applications = db.execute(
        select(Application.id, Application.organization_id, Application.name,
               Application.base_url, Application.is_active).order_by(Application.name)
    ).mappings().all()
    pending = db.execute(
        select(Invitation.id, Invitation.organization_id, Invitation.email, Invitation.expires_at)
        .where(Invitation.accepted_at.is_(None), Invitation.expires_at > func.now())
        .order_by(Invitation.expires_at)
    ).mappings().all()
    return {
        "organizations": organizations,
        "members": members,
        "applications": applications,
        "invitations": pending,
    }
