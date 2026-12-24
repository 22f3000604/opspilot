import uuid

from sqlalchemy import Boolean, CheckConstraint, Column, DateTime, ForeignKey, Integer, String, UUID, func

from app.database import Base


class MonitoringCheck(Base):
    __tablename__ = "monitoring_checks"

    id = Column(UUID, primary_key=True, default=uuid.uuid4)
    application_id = Column(
        UUID, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    endpoint = Column(String(500), default="/health", nullable=False)
    interval_seconds = Column(Integer, default=30, nullable=False)
    timeout_seconds = Column(Integer, default=5, nullable=False)
    expected_status = Column(Integer, default=200, nullable=False)
    is_enabled = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        CheckConstraint("interval_seconds > 0", name="ck_monitor_interval"),
        CheckConstraint("timeout_seconds > 0", name="ck_monitor_timeout"),
        CheckConstraint("expected_status BETWEEN 100 AND 599", name="ck_monitor_status"),
    )
