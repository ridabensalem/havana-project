"""The only place that reads the time. Business code calls clock.now()."""

from datetime import UTC, datetime, timedelta

from django.conf import settings
from django.utils import timezone

DEMO_EVENING = datetime(2026, 12, 25, 18, 40, tzinfo=UTC)


def now() -> datetime:
    if not settings.DEMO_MODE:
        return real_now()
    if settings.DEMO_CLOCK == "frozen":
        return DEMO_EVENING
    return DEMO_EVENING + timedelta(seconds=real_now().timestamp() % _round_seconds())


def _round_seconds() -> int:
    return int(settings.DEMO_ROUND_MINUTES * 60)


def demo_round() -> int:
    """Which evening of the public demo this is. The invented data only fits that evening."""
    return int(real_now().timestamp() // _round_seconds())


def real_now() -> datetime:
    """Only for signing people out. A frozen demo clock must never keep a session open."""
    return timezone.now()  # noqa: TID251
