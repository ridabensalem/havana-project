"""Live updates: every bed change is announced, and an announcement says nothing about guests."""

import json
from datetime import timedelta

import pytest
import redis
from asgiref.sync import async_to_sync
from django.conf import settings
from django.db import connection
from django.test import Client

from modules.access import sessions
from modules.access.api import Role
from modules.core import clock, live, rls
from modules.core.models import OutboxEvent
from modules.core.tasks import publish_due_events
from testing import send, signed_in


def events():
    with rls.system():
        return list(OutboxEvent.objects.order_by("id"))


@pytest.fixture
def shelter(committed_world):
    """A world with real commits, someone at intake, and everything Redis hears about it."""
    world = committed_world
    world.client = signed_in(world.staff(Role.INTAKE_WORKER))
    world.held = world.bed("1-01")
    world.body = {"bed": world.held.pk, "guest": world.guest("Zebulon").pk}
    with redis.Redis.from_url(settings.REDIS_URL) as server, server.pubsub() as heard:
        heard.subscribe(live.channel(world.here.pk))
        assert heard.get_message(timeout=5)["type"] == "subscribe"

        def messages():
            found = []
            while message := heard.get_message(timeout=0.3):
                found.append(json.loads(message["data"]))
            return found

        world.messages = messages
        yield world


def test_every_bed_change_is_announced_once(shelter):
    client = shelter.client
    held = send(client, "POST", "bed-holds", shelter.body).json()["id"]
    assert len(shelter.messages()) == 1
    changes = [
        ("POST", f"bed-holds/{held}/move", {"bed": shelter.bed("1-02").pk}),
        ("DELETE", None, None),
        ("POST", "bed-holds", shelter.body),
        ("POST", "stays", "hold"),
        ("POST", "check-out", {"destination": "not_said"}),
        ("POST", f"beds/{shelter.held.pk}/ready", None),
    ]
    for method, path, body in changes:
        if method == "DELETE":
            path = f"bed-holds/{held}"
        if body == "hold":
            body = {"hold": held}
        if path == "check-out":
            path = f"stays/{held}/check-out"
        answer = send(client, method, path, body)
        assert answer.status_code in (200, 201, 204), answer.content
        if answer.content:
            held = answer.json().get("id", held)
        assert len(shelter.messages()) == 1, path


def test_an_announcement_never_contains_guest_data(shelter):
    send(shelter.client, "POST", "bed-holds", shelter.body)
    [message] = shelter.messages()
    assert set(message) == {"type", "version"}
    assert message["type"] == "beds_changed"
    assert isinstance(message["version"], int)
    columns = {field.name for field in OutboxEvent._meta.get_fields()}
    assert columns == {"id", "type", "site_id", "due_at", "published_at"}


def test_a_refused_change_announces_nothing(shelter):
    send(shelter.client, "POST", "bed-holds", shelter.body)
    shelter.messages()
    before = len(events())
    other = {"bed": shelter.held.pk, "guest": shelter.guest().pk}
    assert send(shelter.client, "POST", "bed-holds", other).status_code == 409
    assert shelter.messages() == []
    assert len(events()) == before


def test_a_change_is_announced_later_when_redis_was_down(shelter, settings):
    real, settings.REDIS_URL = settings.REDIS_URL, "redis://127.0.0.1:1/0"
    assert send(shelter.client, "POST", "bed-holds", shelter.body).status_code == 201
    assert shelter.messages() == []
    settings.REDIS_URL = real
    publish_due_events()
    assert len(shelter.messages()) == 1
    publish_due_events()
    assert shelter.messages() == [], "running the job again sends nothing twice"


def test_the_end_of_a_hold_is_announced(shelter, monkeypatch):
    send(shelter.client, "POST", "bed-holds", shelter.body)
    shelter.messages()
    start = clock.now()
    for minutes, announced in ((14, 0), (16, 1), (17, 0)):
        monkeypatch.setattr(
            clock, "now", lambda minutes=minutes: start + timedelta(minutes=minutes)
        )
        publish_due_events()
        assert len(shelter.messages()) == announced, minutes


def test_the_stream_sends_only_what_the_architecture_allows(shelter):
    async def listen():
        stream = live.stream(shelter.here.pk, "here")
        first = await anext(stream)
        from asgiref.sync import sync_to_async

        await sync_to_async(send)(shelter.client, "POST", "bed-holds", shelter.body)
        second = await anext(stream)
        await stream.aclose()
        return first, second

    first, second = async_to_sync(listen)()
    assert first == "retry: 1000\nevent: ready\ndata: {}\n\n"
    assert second.startswith("data: ") and second.endswith("\n\n")
    message = json.loads(second.removeprefix("data: "))
    assert set(message) == {"type", "site", "version"}
    assert (message["type"], message["site"]) == ("beds_changed", "here")


def test_the_stream_shows_life_and_then_ends(monkeypatch):
    monkeypatch.setattr(live, "HEARTBEAT", 0.05)
    monkeypatch.setattr(live, "LONGEST", 0.12)

    async def listen():
        return [part async for part in live.stream("nobody", "here")]

    parts = async_to_sync(listen)()
    assert len(parts) >= 2
    assert set(parts[1:]) == {"event: heartbeat\ndata: {}\n\n"}


def test_the_stream_ends_quietly_without_redis(settings):
    settings.REDIS_URL = "redis://127.0.0.1:1/0"

    async def listen():
        return [part async for part in live.stream("nobody", "here")]

    assert async_to_sync(listen)() == []


def test_only_the_own_shelter_can_be_followed(world):
    client = signed_in(world.staff(Role.INTAKE_WORKER))
    answer = client.get("/api/v1/live?site=here")
    assert (answer.status_code, answer["Content-Type"]) == (200, "text/event-stream")
    assert answer["Cache-Control"] == "no-store"
    for site in ("there", "elsewhere", "nowhere", ""):
        answer = client.get(f"/api/v1/live?site={site}")
        assert (answer.status_code, answer.json()["code"]) == (404, "not_found")


def test_following_the_board_holds_no_database_connection(shelter):
    answer = shelter.client.get("/api/v1/live?site=here")
    assert answer.status_code == 200
    assert connection.connection is None


def test_following_the_board_does_not_keep_a_shared_computer_signed_in(shelter, monkeypatch):
    shelter.client.get("/api/v1/me")
    start = clock.real_now()
    limit = sessions.SHARED_COMPUTER_LIMIT
    stream = {"accept": "text/event-stream"}

    def ask(after, address, headers):
        monkeypatch.setattr(clock, "real_now", lambda: start + after)
        client = Client(headers=headers)
        client.cookies = shelter.client.cookies
        return client.get(address).status_code

    assert ask(limit / 2, "/api/v1/live?site=here", stream) == 200
    assert ask(limit / 2, "/api/v1/sites/here/board", {"x-background": "1"}) == 200
    assert ask(limit * 1.2, "/api/v1/live?site=here", stream) == 401


def test_staff_can_only_announce_for_their_own_shelter(world):
    from django.db import DatabaseError, transaction

    from modules.access.api import load_actor

    with rls.acting(load_actor(world.staff(Role.INTAKE_WORKER)).context()):
        live.announce("beds_changed", world.here.pk)
        with pytest.raises(DatabaseError, match="row-level security"), transaction.atomic():
            live.announce("beds_changed", world.there.pk)
