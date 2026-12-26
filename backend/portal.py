"""Launch an isolated copy of the existing Flask application, without editing it."""
import importlib.util
import os
import secrets
import sqlite3
import sys
from pathlib import Path
from time import monotonic

from flask import g, request, got_request_exception
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
from app.telemetry import observed


def launch(source):
    os.environ["EMP_DATABASE"] = str(Path("portal-demo.sqlite3").resolve())
    os.environ["SECRET_KEY"] = secrets.token_hex(32)
    spec = importlib.util.spec_from_file_location("exam_portal", source)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    portal = module.app

    if os.getenv("PORTAL_SIMULATE_DB") == "1":
        connect = module.get_db
        marker = Path("/tmp/portal-db-offline")

        def simulated_connection():
            if marker.exists() or Path("/sandbox/offline").exists():
                raise sqlite3.OperationalError("Simulated database outage")
            return connect()

        module.get_db = simulated_connection

    @got_request_exception.connect_via(portal)
    def record_exception(sender, exception, **kwargs):
        if hasattr(g, "event"):
            g.event["error_type"] = "sqlite_error" if isinstance(exception, sqlite3.Error) else "application_error"

    @portal.get("/health")
    def health():
        try:
            db = module.get_db()
        except sqlite3.Error:
            g.event["error_type"] = "sqlite_connection"
            return {"status": "unavailable"}, 503
        try:
            db.execute("SELECT 1 FROM users LIMIT 1").fetchone()
            return {"status": "ready"}
        except sqlite3.Error:
            g.event["error_type"] = "sqlite_query"
            return {"status": "unavailable"}, 503

    @portal.before_request
    def start():
        g.start = monotonic()
        g.scope = observed(os.getenv("OTLP_URL", "http://127.0.0.1:4318"), "exam-portal",
                           request.endpoint or "unknown", TraceContextTextMapPropagator().extract(request.headers))
        g.event = g.scope.__enter__()

    @portal.after_request
    def finish(response):
        g.event.update(ok=response.status_code < 500, ms=(monotonic()-g.start)*1000, code=response.status_code)
        g.scope.__exit__(None, None, None)
        return response

    return portal


if __name__ == "__main__":
    launch(sys.argv[1]).run(host=os.getenv("PORTAL_BIND", "127.0.0.1"), port=5000, debug=False)
