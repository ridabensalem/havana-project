"""A request can be followed from the app to the database, and no guest can be found in that."""

import json
import logging

import pytest
from django.db import connection
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from modules.core import tracing
from modules.core.logs import Plain
from modules.guests.models import Guest
from testing import signed_in

TRACE = "4bf92f3577b34da6a3ce929d0e0e4736"
FROM_THE_APP = {"traceparent": f"00-{TRACE}-00f067aa0ba902b7-01"}


@pytest.fixture
def spans():
    kept = InMemorySpanExporter()
    tracing.start(kept, at_once=True)
    yield kept
    tracing.stop()


def everything(spans):
    return json.dumps([json.loads(span.to_json()) for span in spans.get_finished_spans()])


def test_one_number_leads_from_the_app_to_each_query(spans, world):
    worker = signed_in(world.staff("intake_worker"))
    spans.clear()
    assert worker.get("/api/v1/me", headers=FROM_THE_APP).status_code == 200
    found = spans.get_finished_spans()
    request = next(span for span in found if span.name == "GET api/v1/me")
    queries = [span for span in found if span is not request]
    assert {format(span.context.trace_id, "032x") for span in found} == {TRACE}
    assert "SELECT access_roleassignment" in {span.name for span in queries}
    assert {span.parent.span_id for span in queries} == {request.context.span_id}


def test_the_database_sees_the_same_number(spans, db):
    with tracing.span("test"), tracing.queries(), connection.cursor() as cursor:
        cursor.execute(
            "SELECT query FROM pg_stat_activity WHERE pid = pg_backend_pid() AND %s", [True]
        )
        seen = cursor.fetchone()[0]
    number = format(spans.get_finished_spans()[-1].context.trace_id, "032x")
    assert f"traceparent='00-{number}-" in seen


def test_no_guest_and_no_id_is_in_a_trace(spans, world):
    site = world.here
    worker = signed_in(world.staff("intake_worker"))
    answer = worker.post(
        "/api/v1/guests/duplicate-check",
        {"nickname": "Zanzibar", "birth_year": 1951, "site": site.slug},
        content_type="application/json",
    )
    assert answer.status_code == 200
    worker.get(f"/api/v1/sites/{site.slug}/board?search=Zanzibar")
    worker.get("/Zanzibar")
    text = everything(spans)
    for secret in (
        "Zanzibar",
        "zanzibar",
        "1951",
        f'"{site.slug}"',
        "sites/here",
        str(site.pk),
        "@example",
    ):
        assert secret not in text
    assert "api/v1/sites/<slug:slug>/board" in text


def test_a_name_in_place_of_a_method_is_not_kept(spans, client, db):
    client.generic("ZANZIBAR", "/api/v1/health")
    assert "ZANZIBAR" not in everything(spans)


def test_an_error_leaves_its_kind_but_not_its_words(spans, db):
    with pytest.raises(ValueError, match="Zanzibar"), tracing.span("job"):
        raise ValueError("Zanzibar has no bed")
    text = everything(spans)
    assert "ValueError" in text
    assert "Zanzibar" not in text


def test_without_an_address_nothing_is_traced(client, db):
    assert tracing.trace_number() == ""
    assert client.get("/api/v1/me", headers=FROM_THE_APP).status_code == 401


def test_an_unexpected_error_is_logged_without_its_words(world, monkeypatch, caplog):
    def fail(*args, **kwargs):
        raise ValueError("Zanzibar, born 1951")

    site = world.here
    worker = signed_in(world.staff("intake_worker"))
    worker.raise_request_exception = False
    monkeypatch.setattr("modules.beds.views.selectors.board", fail)
    assert worker.get(f"/api/v1/sites/{site.slug}/board").status_code == 500
    lines = "\n".join(Plain().format(record) for record in caplog.records)
    assert "GET api/v1/sites/<slug:slug>/board 500" in lines
    assert "ValueError" in lines
    assert "test_tracing.py" in lines
    for secret in ("Zanzibar", "1951", "sites/here"):
        assert secret not in lines


def test_a_failed_job_is_logged_without_its_words():
    try:
        Guest.objects.none().get(nickname="Zanzibar")
    except Guest.DoesNotExist as error:
        record = logging.LogRecord(
            "celery.app.trace", logging.ERROR, "", 0, "Task raised %s", (error,),
            (type(error), Guest.DoesNotExist("Zanzibar"), error.__traceback__),
        )  # fmt: skip
    line = Plain().format(record)
    assert "DoesNotExist" in line
    assert "Zanzibar" not in line


def test_a_log_line_stays_one_line():
    record = logging.LogRecord("x", logging.WARNING, "", 0, "a\nERROR b\r%s", ("c\n",), None)
    assert len(Plain().format(record).splitlines()) == 1
