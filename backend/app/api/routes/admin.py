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
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access required")

    org_id = user.organization_id
    members = db.execute(
        select(User.id, User.name, User.email, User.role, User.is_active)
        .where(User.organization_id == org_id)
        .order_by(User.name)
    ).mappings().all()
    applications = db.execute(
        select(Application.id, Application.name, Application.base_url, Application.is_active)
        .where(Application.organization_id == org_id)
        .order_by(Application.name)
    ).mappings().all()
    pending = db.execute(
        select(Invitation.id, Invitation.email, Invitation.expires_at)
        .where(
            Invitation.organization_id == org_id,
            Invitation.accepted_at.is_(None),
            Invitation.expires_at > func.now(),
        )
        .order_by(Invitation.expires_at)
    ).mappings().all()
    return {
        "organization": db.get(Organization, org_id).name,
        "members": members,
        "applications": applications,
        "invitations": pending,
    }
