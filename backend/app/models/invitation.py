import uuid

from sqlalchemy import Column, String, UUID, DateTime, ForeignKey, func

from app.database import Base


class Invitation(Base):
    __tablename__ = "invitations"

    id = Column(UUID, primary_key=True, default=uuid.uuid4)

    organization_id = Column(
        UUID, ForeignKey("organizations.id"), nullable=False
    )

    invited_by = Column(
        UUID, ForeignKey("users.id"), nullable=False
    )

    email = Column(String(255), nullable=False)
    token_hash = Column(String(255), unique=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    accepted_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)