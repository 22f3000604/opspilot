"""Export only fixed labels, opaque monitor IDs and numeric status/latency."""
import json
from contextlib import contextmanager
from functools import lru_cache
from time import time_ns

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.logs import LoggerProvider
from opentelemetry.sdk.logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor


@lru_cache
def providers(url, name):
    base = url.rstrip("/") + "/v1/"
    resource = Resource.create({"service.name": name})
    traces = TracerProvider(resource=resource)
    traces.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=base+"traces", timeout=2)))
    logs = LoggerProvider(resource=resource)
    logs.add_log_record_processor(BatchLogRecordProcessor(OTLPLogExporter(endpoint=base+"logs", timeout=2)))
    reader = PeriodicExportingMetricReader(
        OTLPMetricExporter(endpoint=base+"metrics", timeout=2), export_interval_millis=5000)
    metrics = MeterProvider(resource=resource, metric_readers=[reader])
    meter = metrics.get_meter(name)
    return (traces.get_tracer(name), logs.get_logger(name),
            meter.create_counter("opspilot_checks"), meter.create_histogram("opspilot_latency_ms"))


@contextmanager
def observed(url, service, key, context=None):
    if not url:
        yield {}
        return
    tracer, logger, count, latency = providers(url, service)
    with tracer.start_as_current_span("HTTP check", context=context, record_exception=False,
                                      set_status_on_exception=False) as span:
        event = {"trace_id": format(span.get_span_context().trace_id, "032x")}
        yield event
        outcome = "success" if event["ok"] else "failure"
        labels = {"source": service, "monitor": key, "outcome": outcome}
        count.add(1, labels)
        latency.record(event["ms"], labels)
        span.set_attributes({**labels, "http.response.status_code": event["code"]})
        if not event["ok"]:
            span.set_status(trace.StatusCode.ERROR)
        body = f"{key} {outcome} HTTP {event['code']} {event['trace_id']}"
        if "error_type" in event:
            # Only fixed categories, never exception messages, SQL or request data.
            span.set_attribute("error.type", event["error_type"])
            body = json.dumps({**labels, "trace_id": event["trace_id"], "code": event["code"],
                               "error_type": event["error_type"]})
        logger.emit(timestamp=time_ns(), body=body, attributes=labels)
