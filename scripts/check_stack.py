"""Read-only check for the local compose deployment. Run after a few monitored requests."""
import asyncio
import os
import sys
from pathlib import Path

import httpx
from dotenv import dotenv_values
from redis import Redis
from temporalio.client import Client


def check_stack():
    failures = []
    local = dotenv_values(Path(__file__).resolve().parents[1] / ".local/stack.env")
    api_port = int(os.getenv("API_HOST_PORT") or local.get("API_HOST_PORT") or 8000)
    portal_port = int(os.getenv("PORTAL_HOST_PORT") or local.get("PORTAL_HOST_PORT") or 5000)

    def check(name, operation):
        try:
            value = operation()
            if not value:
                raise ValueError("no data yet")
            print(f"OK    {name}")
        except Exception as error:
            print(f"CHECK {name} ({type(error).__name__})")
            failures.append(name)

    with httpx.Client(trust_env=False, timeout=3) as client:
        def get(port, path, **params):
            return client.get(f"http://127.0.0.1:{port}/{path}", params=params).raise_for_status()

        check("API and database", lambda: get(api_port, "ready").json()["status"] == "ready")
        check("React", lambda: "OpsPilot" in get(api_port, "login").text)
        check("Flask and SQLite", lambda: get(portal_port, "health").json()["status"] == "ready")
        check("Grafana", lambda: get(3000, "api/health").json()["database"] == "ok")
        check("Prometheus metrics", lambda: get(9090, "api/v1/query",
              query="opspilot_checks_total").json()["data"]["result"])
        check("Loki events", lambda: get(3100, "loki/api/v1/query_range",
              query='{service_name="opspilot"}', limit=1).json()["data"]["result"])
        check("Tempo traces", lambda: get(3200, "api/search",
              tags="service.name=opspilot", limit=1).json()["traces"])
        check("Redis", lambda: Redis(socket_timeout=2, socket_connect_timeout=2).ping())

    async def temporal():
        client = await Client.connect("127.0.0.1:7233")
        return await client.service_client.check_health()

    check("Temporal", lambda: asyncio.run(asyncio.wait_for(temporal(), 5)))
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(check_stack())
