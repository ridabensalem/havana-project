"""The only place that reads the time. Business code calls clock.now()."""

from datetime import UTC, datetime

from django.conf import settings
from django.utils import timezone

DEMO_EVENING = datetime(2026, 12, 25, 18, 40, tzinfo=UTC)


def now() -> datetime:
    if settings.DEMO_MODE and settings.DEMO_CLOCK == "frozen":
        return DEMO_EVENING
    return timezone.now()  # noqa: TID251
