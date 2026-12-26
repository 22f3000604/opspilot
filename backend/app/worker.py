"""Run separately with python -m app.worker."""
import logging
from time import sleep
from sqlalchemy import select
from app.database import SessionLocal
from app.models import Application, MonitoringCheck as Check
from app.services.monitoring import run_check


def tick():
    with SessionLocal() as db:
        ids = db.scalars(select(Check.id).where(Check.is_enabled)).all()
    for key in ids:
        try:
            with SessionLocal() as db:
                check = db.scalar(select(Check).where(Check.id == key).with_for_update(skip_locked=True))
                if check:
                    run_check(db, check, db.get(Application, check.application_id), scheduled=True)
        except Exception:
            logging.exception("Unable to run monitor %s", key)


if __name__ == "__main__":
    while True:
        try:
            tick()
        except Exception:
            logging.exception("Scheduler unavailable")
        sleep(2)
