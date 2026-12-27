"""Follows a request from the app to the database. Off until OTEL_EXPORTER_OTLP_ENDPOINT is set.

The library can write down each address, query and error by itself, and those hold names. So we
write every span here, with a fixed list of what it may say. See docs/decisions/0019-tracing.md.
"""

import re
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager, nullcontext
from typing import Any

from django.db import connection
from django.http import HttpRequest, HttpResponse
from opentelemetry import trace
from opentelemetry.context import Context
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    SimpleSpanProcessor,
    SpanExporter,
)
from opentelemetry.sdk.trace.sampling import TraceIdRatioBased
from opentelemetry.trace import SpanKind, StatusCode
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

METHODS = {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"}
COMMANDS = {"SELECT", "INSERT", "UPDATE", "DELETE"}
TABLE = re.compile(r'(?:\bFROM|\bINTO|^UPDATE)\s+"(\w+)"')

_provider: TracerProvider | None = None


def start(exporter: SpanExporter, *, share: float = 1, at_once: bool = False) -> None:
    global _provider
    # A browser may name the trace, but not decide that we keep it.
    _provider = TracerProvider(
        sampler=TraceIdRatioBased(share),
        resource=Resource.create({"service.name": "havana"}),
        shutdown_on_exit=not at_once,
    )
    processor = SimpleSpanProcessor(exporter) if at_once else BatchSpanProcessor(exporter)
    _provider.add_span_processor(processor)


def stop() -> None:
    global _provider
    if _provider:
        _provider.shutdown()
    _provider = None


def trace_number() -> str:
    """Goes into each log line, so that a line leads to its trace."""
    context = trace.get_current_span().get_span_context()
    return format(context.trace_id, "032x") if context.is_valid else ""


@contextmanager
def span(
    name: str, kind: SpanKind = SpanKind.INTERNAL, parent: Context | None = None
) -> Iterator[trace.Span]:
    if _provider is None:
        yield trace.INVALID_SPAN
        return
    with _provider.get_tracer("havana").start_as_current_span(
        name, context=parent, kind=kind, record_exception=False, set_status_on_exception=False
    ) as current:
        try:
            yield current
        except Exception as error:
            _failed(current, type(error).__name__)
            raise


def _failed(current: trace.Span, kind: str) -> None:
    current.set_attribute("error.type", kind)
    current.set_status(StatusCode.ERROR)


def _query(execute: Callable[..., Any], sql: str, params: Any, many: bool, context: Any) -> Any:
    command = sql.split(None, 1)[0].upper() if sql.strip() else ""
    command = command if command in COMMANDS else "OTHER"
    table = TABLE.search(sql)
    with span(f"{command} {table[1]}" if table else command, SpanKind.CLIENT) as current:
        current.set_attribute("db.system.name", "postgresql")
        current.set_attribute("db.operation.name", command)
        if table:
            current.set_attribute("db.collection.name", table[1])
        # PostgreSQL shows this next to a query that is slow right now.
        carrier: dict[str, str] = {}
        TraceContextTextMapPropagator().inject(carrier)
        note = f" /*traceparent='{carrier['traceparent']}'*/" if carrier else ""
        return execute(sql + note, params, many, context)


def queries() -> AbstractContextManager[None]:
    return connection.execute_wrapper(_query) if _provider else nullcontext()


def route(request: HttpRequest) -> str:
    """The pattern of the address. The address itself can hold what someone typed."""
    match = request.resolver_match
    return match.route if match else "unknown address"


def method(request: HttpRequest) -> str:
    return request.method if request.method in METHODS else "OTHER"


class Traced:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        # The health check comes every 5 seconds and says nothing.
        if _provider is None or request.path == "/api/v1/health":
            return self.get_response(request)
        parent = TraceContextTextMapPropagator().extract(
            {"traceparent": request.headers.get("traceparent", "")}
        )
        with span(method(request), SpanKind.SERVER, parent) as current, queries():
            response = self.get_response(request)
            current.update_name(f"{method(request)} {route(request)}")
            current.set_attribute("http.request.method", method(request))
            current.set_attribute("http.route", route(request))
            current.set_attribute("http.response.status_code", response.status_code)
            if response.status_code >= 500:
                _failed(current, str(response.status_code))
            return response


_jobs: dict[str, AbstractContextManager[None]] = {}


@contextmanager
def _job(name: str) -> Iterator[None]:
    with span(name, SpanKind.CONSUMER), queries():
        yield


def job_begins(task_id: str, task: Any, **_: Any) -> None:
    if _provider:
        _jobs[task_id] = _job(task.name)
        _jobs[task_id].__enter__()


def job_ends(task_id: str, **_: Any) -> None:
    if job := _jobs.pop(task_id, None):
        job.__exit__(None, None, None)
