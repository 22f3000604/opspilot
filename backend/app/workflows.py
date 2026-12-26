"""Temporal records incident IDs only. Diagnosis runs in retryable activities."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import UUID

from temporalio import activity, workflow
from temporalio.client import Client
from temporalio.common import RetryPolicy, WorkflowIDReusePolicy
from temporalio.exceptions import WorkflowAlreadyStartedError
from temporalio.worker import Worker

with workflow.unsafe.imports_passed_through():
    from sqlalchemy import select
    from app.config import settings
    from app.database import SessionLocal
    from app.models import Incident
    from app.services.investigation import diagnostics

QUEUE = "incident-diagnostics"


@activity.defn
def gather_signals(key: str) -> None:
    with SessionLocal() as db:
        incident = db.get(Incident, UUID(key))
        if not incident:
            return
        signals = diagnostics(incident)["signals"]
        if "Unavailable" in signals.values() and activity.info().attempt < 3:
            raise RuntimeError("Telemetry still unavailable")
        db.refresh(incident, with_for_update=True)
        if "signals" not in incident.evidence[-1]:
            incident.evidence = [incident.evidence[0], dict(incident.evidence[1], signals=signals)]
            db.commit()


@workflow.defn
class Investigate:
    @workflow.run
    async def run(self, key: str) -> None:
        await workflow.sleep(15)
        await workflow.execute_activity(gather_signals, key, start_to_close_timeout=timedelta(seconds=30),
                                        retry_policy=RetryPolicy(maximum_attempts=3))


def pending():
    with SessionLocal() as db:
        rows = db.scalars(select(Incident).where(Incident.evidence[1]["signals"].as_string().is_(None))
                          .order_by(Incident.started_at).limit(100))
        return [str(row.id) for row in rows]


async def main():
    client = await Client.connect(settings.TEMPORAL_ADDRESS or "127.0.0.1:7233")
    with ThreadPoolExecutor(max_workers=5) as pool:
        async with Worker(client, task_queue=QUEUE, workflows=[Investigate], activities=[gather_signals],
                          activity_executor=pool, max_concurrent_activities=5):
            while True:
                for key in await asyncio.to_thread(pending):
                    try:
                        await client.start_workflow(Investigate.run, key, id="incident-" + key,
                                                    task_queue=QUEUE,
                                                    id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY)
                    except WorkflowAlreadyStartedError:
                        pass
                await asyncio.sleep(5)


if __name__ == "__main__":
    asyncio.run(main())
