"""Evaluate the shared demo portal's business requests separately from synthetic traffic."""
import math
import httpx
from app.config import settings


def portal_rule(url):
    if not settings.OTLP_URL or url != settings.PORTAL_HEALTH_URL:
        return None
    selector = '{source="exam-portal",monitor!="health"}'
    query = "sum by (outcome) (increase(opspilot_checks_total" + selector + "[5m]))"
    try:
        with httpx.Client(timeout=1, trust_env=False) as client:
            def samples(expr):
                response = client.get(settings.PROMETHEUS_URL + "/api/v1/query", params={"query": expr})
                response.raise_for_status()
                return response.json()["data"]["result"]

            counts = {row["metric"]["outcome"]: float(row["value"][1]) for row in samples(query)}
            total = sum(counts.values())
            if not math.isfinite(total) or total < 20:
                return None
            rate = 100 * counts.get("failure", 0) / total
            if rate > settings.ERROR_LIMIT_PERCENT:
                return f"Portal 5xx rate {rate:.1f}% over 5m (about {total:.0f} requests)"
            expr = "histogram_quantile(0.95, sum by (le) (rate(opspilot_latency_ms_bucket" + selector + "[5m])))"
            rows = samples(expr)
            if rows:
                p95 = float(rows[0]["value"][1])
                if math.isfinite(p95) and p95 > settings.LATENCY_LIMIT_MS:
                    return f"Portal p95 latency {p95:.0f} ms over 5m"
    except (httpx.HTTPError, ValueError, TypeError, KeyError, IndexError):
        # A monitoring outage is not proof of application recovery.
        return "unknown"
    return None
