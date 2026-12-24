import uuid

from sqlalchemy import Boolean, CheckConstraint, Column, DateTime, Float, ForeignKey, Index, Integer, String, UUID, func

from app.database import Base


class MonitoringResult(Base):
    __tablename__ = "monitoring_results"

    id = Column(UUID, primary_key=True, default=uuid.uuid4)
    check_id = Column(
        UUID, ForeignKey("monitoring_checks.id", ondelete="CASCADE"), nullable=False
    )
    # Timeouts and connection failures have no HTTP response.
    status_code = Column(Integer, nullable=True)
    response_time_ms = Column(Float, nullable=False)
    is_healthy = Column(Boolean, nullable=False)
    error_message = Column(String(500), nullable=True)
    checked_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        Index("ix_results_check_time", "check_id", "checked_at"),
        CheckConstraint("response_time_ms >= 0", name="ck_result_latency"),
        CheckConstraint("status_code BETWEEN 100 AND 599", name="ck_result_status"),
    )
