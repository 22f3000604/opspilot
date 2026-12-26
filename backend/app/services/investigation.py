"""Read-only per-incident tools. Callers must authorize the incident before entry."""
import asyncio
import json
from datetime import UTC
from typing import TypedDict

import httpx
from langgraph.graph import StateGraph, START, END
from mcp.server.fastmcp import FastMCP
from mcp.shared.memory import create_connected_server_and_client_session
from redis import Redis, RedisError

from app.config import settings


def cloud():
    return bool(settings.OPENAI_API_KEY and settings.OPENAI_MODEL)


def tools_for(incident):
    tools = FastMCP("Incident diagnostics")
    monitor = str(incident.check_id)
    trace_id = incident.evidence[-1].get("trace_id")
    timestamp = int(incident.started_at.replace(tzinfo=UTC).timestamp())

    async def fetch(url, **params):
        async with httpx.AsyncClient(timeout=3, trust_env=False) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            return response.json()

    @tools.tool()
    async def metrics() -> str:
        query = 'sum(increase(opspilot_checks_total{monitor="%s",outcome="failure"}[5m]))' % monitor
        body = await fetch(settings.PROMETHEUS_URL + "/api/v1/query", query=query, time=timestamp+10)
        rows = body["data"]["result"]
        return f"Estimated failed checks in 5m: {float(rows[0]['value'][1]):.1f}" if rows else "No samples"

    @tools.tool()
    async def logs() -> str:
        body = await fetch(settings.LOKI_URL + "/loki/api/v1/query_range",
                           query='{service_name="opspilot"} |= "' + monitor + ' failure"',
                           start=(timestamp-300)*10**9, end=(timestamp+2)*10**9, limit=100)
        lines = [line for row in body["data"]["result"] for _, line in row["values"]]
        return f"Failure events in 5m (limit 100): {len(lines)}"

    @tools.tool()
    async def traces() -> str:
        if not trace_id:
            return "Trace not recorded"
        body = await fetch(settings.TEMPO_URL + "/api/traces/" + trace_id)
        spans = [span for batch in body["batches"] for group in batch.get("scopeSpans", [])
                 for span in group["spans"]]
        failed = sum(span.get("status", {}).get("code") in (2, "STATUS_CODE_ERROR") for span in spans)
        return f"Spans: {len(spans)}, failed: {failed}"

    return tools


class State(TypedDict, total=False):
    signals: dict
    report: str


def generate(evidence, signals):
    samples = [{k: row[k] for k in ("error", "ms")} for row in evidence]
    prompt = ("Offer one tentative incident hypothesis, uncertainty and one verification step. "
              "Cite only the numbered probes or named signals below. No commands. "
              "Never claim a confirmed cause or recovery. " +
              json.dumps({"probe_1": samples[0], "probe_2": samples[1], **signals}))
    if cloud():
        response = httpx.post("https://api.openai.com/v1/responses", timeout=35, trust_env=False,
                              headers={"Authorization": "Bearer " + settings.OPENAI_API_KEY},
                              json={"model": settings.OPENAI_MODEL, "store": False, "input": prompt,
                                    "max_output_tokens": 600})
        response.raise_for_status()
        data = response.json()
        if data.get("status") != "completed":
            raise ValueError("Incomplete response")
        report = " ".join(part["text"] for item in data["output"] for part in item.get("content", [])
                          if part["type"] == "output_text")
    else:
        response = httpx.post("http://127.0.0.1:11434/api/generate", timeout=30, trust_env=False,
                              json={"model": settings.OLLAMA_MODEL, "stream": False,
                                    "options": {"num_predict": 180}, "prompt": prompt})
        response.raise_for_status()
        report = response.json()["response"]
    if not report.strip():
        raise ValueError("Empty response")
    return report.strip()[:1500]


async def collect(incident):
    if not settings.OTLP_URL:
        return {}
    async with create_connected_server_and_client_session(tools_for(incident)) as session:
        async def read(name):
            result = await session.call_tool(name, {})
            return name, "Unavailable" if result.isError else result.content[0].text

        return dict(await asyncio.gather(*(read(n) for n in ("metrics", "logs", "traces"))))


def diagnostics(incident, analyze=False):
    key = "signals:" + str(incident.id)

    def retrieve(state):
        cache = None
        if settings.REDIS_URL:
            try:
                cache = Redis.from_url(settings.REDIS_URL, socket_connect_timeout=.3, socket_timeout=.3)
                cached = cache.get(key)
                if cached:
                    return {"signals": json.loads(cached)}
            except RedisError:
                cache = None
        signals = asyncio.run(collect(incident))
        if cache and signals and "Unavailable" not in signals.values():
            try:
                cache.setex(key, 60, json.dumps(signals))
            except RedisError:
                pass
        return {"signals": signals}

    graph = StateGraph(State)
    graph.add_node("collect", retrieve)
    graph.add_edge(START, "collect")
    if analyze:
        graph.add_node("hypothesis", lambda state: {"report": generate(incident.evidence, state["signals"])})
        graph.add_edge("collect", "hypothesis")
        graph.add_edge("hypothesis", END)
    else:
        graph.add_edge("collect", END)
    return graph.compile().invoke({"signals": {}})
