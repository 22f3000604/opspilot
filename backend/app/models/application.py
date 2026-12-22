import uuid

from sqlalchemy import Column, String, UUID, Boolean, DateTime, ForeignKey, func

from app.database import Base


class Application(Base):
    __tablename__ = "applications"

    id = Column(UUID, primary_key=True, default=uuid.uuid4)

    organization_id = Column(
        UUID, ForeignKey("organizations.id"), nullable=False
    )

    name = Column(String(100), nullable=False)
    base_url = Column(String(2048), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)