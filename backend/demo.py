"""Single-process local demo. No external database or AI service required."""
import os
import secrets
from threading import Event, Thread
from contextlib import asynccontextmanager

import uvicorn
from fastapi import Depends
from fastapi import FastAPI, Response
from sqlalchemy import event

os.environ.update(OPSPILOT_LOCAL_DEMO="1", JWT_SECRET_KEY=secrets.token_hex(32),
                  POSTGRES_USER="demo", POSTGRES_PASSWORD="unused", POSTGRES_DB="demo",
                  POSTGRES_PORT="5432", OTLP_URL="", REDIS_URL="", MONITOR_TARGETS="http://127.0.0.1:8100/health")

from app.api.routes.applications import require_manager
from app.database import Base, engine
from app.main import app
from app.worker import tick

portal = FastAPI()
outage = Event()


@app.post("/api/v1/demo/{state}", dependencies=[Depends(require_manager)])
def simulate(state: str):
    if state == "fail":
        outage.set()
    elif state == "recover":
        outage.clear()
    return {"offline": outage.is_set()}


@portal.get("/health")
def health():
    return Response(status_code=503 if outage.is_set() else 200)


@event.listens_for(engine, "connect")
def foreign_keys(connection, record):
    connection.execute("PRAGMA foreign_keys=ON")


@asynccontextmanager
async def lifespan(api):
    Base.metadata.create_all(engine)
    server = uvicorn.Server(uvicorn.Config(portal, host="127.0.0.1", port=8100))
    stop = Event()

    def scheduler():
        while not stop.wait(2):
            tick()

    threads = [Thread(target=server.run, daemon=True), Thread(target=scheduler, daemon=True)]
    for thread in threads:
        thread.start()
    try:
        yield
    finally:
        stop.set()
        server.should_exit = True
        for thread in threads:
            thread.join(timeout=3)


if __name__ == "__main__":
    app.router.lifespan_context = lifespan
    uvicorn.run(app, host="127.0.0.1", port=8000)
