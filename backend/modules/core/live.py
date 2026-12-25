"""Tells open screens that something changed, never what or about whom.

`announce` writes to the outbox in the transaction of the change. After the commit it goes to
Redis, and from there to every open stream. A job sends whatever was missed or is due later.
"""

import json
import logging
import time
from collections.abc import AsyncIterator
from datetime import datetime, timedelta
from uuid import UUID

import redis
import redis.asyncio
from django.conf import settings
from django.db import transaction

from modules.core import clock, rls
from modules.core.models import OutboxEvent

HEARTBEAT = 20.0
LONGEST = 5 * 60.0
KEEP_FOR = timedelta(days=1)
AT_ONCE = 500

log = logging.getLogger(__name__)


def channel(site_id: UUID | str) -> str:
    return f"live:{site_id}"


def announce(kind: str, site_id: UUID | str, *, at: datetime | None = None) -> None:
    """Call it inside the transaction of the change. `at` is for a change that comes by itself."""
    OutboxEvent.objects.create(type=kind, site_id=site_id, due_at=at or clock.now())
    if at is None:
        transaction.on_commit(publish_due, robust=True)


def publish_due() -> None:
    """Safe to run twice and at the same time. Without Redis the events wait for the job."""
    now = clock.now()
    with rls.system():
        due = list(
            OutboxEvent.objects.select_for_update(skip_locked=True)
            .filter(published_at=None, due_at__lte=now)
            .order_by("id")[:AT_ONCE]
        )
        if not due:
            return
        try:
            with redis.Redis.from_url(
                settings.REDIS_URL, socket_connect_timeout=1, socket_timeout=1
            ) as server:
                for event in due:
                    message = {"type": event.type, "version": event.pk}
                    server.publish(channel(event.site_id), json.dumps(message))
        except redis.RedisError:
            log.warning("Redis did not answer. %s live events wait for the next try.", len(due))
            return
        OutboxEvent.objects.filter(pk__in=[event.pk for event in due]).update(published_at=now)


def forget_old() -> None:
    with rls.system():
        OutboxEvent.objects.filter(published_at__lt=clock.now() - KEEP_FOR).delete()


def _message(data: object, event: str = "") -> str:
    return (f"event: {event}\n" if event else "") + f"data: {json.dumps(data)}\n\n"


async def stream(site_id: UUID | str, slug: str) -> AsyncIterator[str]:
    """Server-sent events for one screen. Uses no database, and ends by itself.

    `ready` says that nothing can be missed from now on, so the screen fetches once.
    """
    server = redis.asyncio.Redis.from_url(settings.REDIS_URL, socket_connect_timeout=1)
    try:
        async with server.pubsub() as heard:
            await heard.subscribe(channel(site_id))
            await heard.get_message(timeout=5)
            yield "retry: 1000\n" + _message({}, "ready")
            ends = time.monotonic() + LONGEST
            while (left := ends - time.monotonic()) > 0:
                found = await heard.get_message(timeout=min(HEARTBEAT, left))
                if found is None:
                    yield _message({}, "heartbeat")
                elif found["type"] == "message":
                    news = json.loads(found["data"])
                    yield _message({"type": news["type"], "site": slug, "version": news["version"]})
    except redis.RedisError:
        log.warning("Redis did not answer, so a live stream ended.")
    finally:
        await server.aclose()
