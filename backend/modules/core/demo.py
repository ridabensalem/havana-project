"""Restores the invented data in design/demo-data.json. Works only in demo mode."""

import json
from functools import cache
from pathlib import Path
from typing import Any

from django.conf import settings
from django.utils.module_loading import import_string

from modules.core import rls


@cache
def data() -> dict[str, Any]:
    content: dict[str, Any] = json.loads(Path(settings.DEMO_DATA).read_text(encoding="utf-8"))
    return content


def reset() -> None:
    if not settings.DEMO_MODE:
        raise RuntimeError("Demo data can only be loaded when DEMO_MODE=1.")
    with rls.system():
        # Each module restores its own tables, in this order. Core knows only their names.
        for name in settings.DEMO_SEEDERS:
            import_string(name)(data())
