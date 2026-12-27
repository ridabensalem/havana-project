"""Restores the invented data in design/demo-data.json. Works only in demo mode."""

import json
from functools import lru_cache
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

from django.conf import settings
from django.core.cache import cache
from django.db import OperationalError, connection
from django.utils.module_loading import import_string

from modules.core import clock, rls
from modules.core.models import AnsweredRequest, OutboxEvent

# Guests whom the design does not name. They make the past week and the old records.
PAST_GUESTS = (
    "Ash Cedar Fern Hazel Heron Juniper Lark Moss Oak Olive Pike Reed Robin Sage Sorrel Swift "
    "Tansy Teal Thorn Vale Willow Yew"
).split()
LINDEN_GUESTS = "Aster Basil Clover Coral Dune Ember Finch Flint Grove Indigo Jade Kestrel".split()
ROWAN_GUESTS = "Iris Marigold Poppy Violet".split()
# Two whose time is over tonight, and one whose closed case is.
OLD_GUESTS = {"Quill": "2024-11-20", "Briar": "2026-09-10", "Rune": "2025-09-01"}


TRIES = 5
ONE_AT_A_TIME = 1840


@lru_cache
def data() -> dict[str, Any]:
    content: dict[str, Any] = json.loads(Path(settings.DEMO_DATA).read_text(encoding="utf-8"))
    return content


def demo_id(kind: str, name: str) -> UUID:
    """The same id after every reset, so that open pages keep working."""
    return uuid5(NAMESPACE_URL, f"https://demo.invalid/{kind}/{name}")


def reset() -> None:
    if not settings.DEMO_MODE:
        raise RuntimeError("Demo data can only be loaded when DEMO_MODE=1.")
    for tries_left in reversed(range(TRIES)):
        try:
            return _reset()
        except OperationalError:  # Someone wrote at the same moment, and PostgreSQL stopped us.
            if not tries_left:
                raise


def begin_again() -> None:
    """Once for each round of a running demo clock, however often a job asks."""
    if not (settings.DEMO_MODE and settings.DEMO_CLOCK == "running"):
        return
    key = f"demo-round:{clock.demo_round()}"
    if not cache.add(key, True, timeout=2 * 60 * settings.DEMO_ROUND_MINUTES):
        return
    try:
        reset()
    except Exception:
        cache.delete(key)
        raise


def _reset() -> None:
    with rls.system():
        with connection.cursor() as cursor:  # Several visitors may ask at once. They take turns.
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", [ONE_AT_A_TIME])
        # An old answer would name a hold that no longer exists.
        AnsweredRequest.objects.all().delete()
        OutboxEvent.objects.all().delete()
        # Each module restores its own tables, in this order. Core knows only their names.
        for name in settings.DEMO_SEEDERS:
            import_string(name)(data())
