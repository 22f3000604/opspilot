import uuid
from sqlalchemy import Column, DateTime, ForeignKey, Index, JSON, String, UUID, text
from app.database import Base


class Incident(Base):
    __tablename__ = "incidents"

    id = Column(UUID, primary_key=True, default=uuid.uuid4)
    check_id = Column(UUID, ForeignKey("monitoring_checks.id", ondelete="CASCADE"), nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=False)
    resolved_at = Column(DateTime(timezone=True))
    target = Column(String(2600), nullable=False)
    evidence = Column(JSON, nullable=False)
    recommendation = Column(String(500), nullable=False)
    analysis = Column(String(1500))
    decision = Column(String(12))
    reviewer = Column(UUID)
    reviewed_at = Column(DateTime(timezone=True))

    __table_args__ = (
        Index("one_active_incident", "check_id", unique=True,
              postgresql_where=text("resolved_at IS NULL"), sqlite_where=text("resolved_at IS NULL")),
    )
