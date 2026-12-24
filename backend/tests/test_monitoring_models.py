from sqlalchemy import select

from app.models import Application, MonitoringCheck, MonitoringResult, Organization


def test_check_history_and_application_cleanup(db):
    org = Organization(name="Test")
    db.add(org)
    db.flush()
    app = Application(organization_id=org.id, name="Portal", base_url="https://example.org")
    db.add(app)
    db.flush()
    check = MonitoringCheck(application_id=app.id)
    db.add(check)
    db.flush()
    assert (check.endpoint, check.interval_seconds, check.timeout_seconds) == ("/health", 30, 5)
    assert check.is_enabled and check.expected_status == 200
    db.add_all([
        MonitoringResult(check_id=check.id, status_code=200, response_time_ms=12, is_healthy=True),
        MonitoringResult(check_id=check.id, response_time_ms=5000, is_healthy=False,
                         error_message="Timeout"),
    ])
    db.flush()
    history = select(MonitoringResult).where(MonitoringResult.check_id == check.id)
    results = db.scalars(history.order_by(MonitoringResult.response_time_ms)).all()
    assert [row.status_code for row in results] == [200, None]
    assert all(row.checked_at for row in results)
    db.delete(app)
    db.flush()
    assert db.scalar(select(MonitoringCheck.id).where(MonitoringCheck.id == check.id)) is None
    assert db.scalar(history) is None
