"""Restores the invented data in design/demo-data.json. Works only in demo mode."""

import json
from functools import cache
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

from django.conf import settings
from django.utils.module_loading import import_string

from modules.core import rls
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


@cache
def data() -> dict[str, Any]:
    content: dict[str, Any] = json.loads(Path(settings.DEMO_DATA).read_text(encoding="utf-8"))
    return content


def demo_id(kind: str, name: str) -> UUID:
    """The same id after every reset, so that open pages keep working."""
    return uuid5(NAMESPACE_URL, f"https://demo.invalid/{kind}/{name}")


def reset() -> None:
    if not settings.DEMO_MODE:
        raise RuntimeError("Demo data can only be loaded when DEMO_MODE=1.")
    with rls.system():
        # An old answer would name a hold that no longer exists.
        AnsweredRequest.objects.all().delete()
        OutboxEvent.objects.all().delete()
        # Each module restores its own tables, in this order. Core knows only their names.
        for name in settings.DEMO_SEEDERS:
            import_string(name)(data())
