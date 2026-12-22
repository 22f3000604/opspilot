import uuid

from sqlalchemy import Column, String, UUID, Boolean, DateTime, ForeignKey, func

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(UUID, primary_key=True, default=uuid.uuid4)

    organization_id = Column(
        UUID, ForeignKey("organizations.id"), nullable=False
    )

    name = Column(String(100), nullable=False)
    email = Column(String(255), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), default="member", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)