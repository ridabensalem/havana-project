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
