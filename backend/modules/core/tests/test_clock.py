from datetime import UTC, datetime, timedelta

from modules.core import clock


def test_frozen_demo_clock_always_shows_the_demo_evening(settings):
    settings.DEMO_MODE = True
    settings.DEMO_CLOCK = "frozen"
    assert clock.now() == datetime(2026, 12, 25, 18, 40, tzinfo=UTC)


def test_running_demo_clock_uses_real_time(settings):
    settings.DEMO_MODE = True
    settings.DEMO_CLOCK = "running"
    assert abs(clock.now() - datetime.now(UTC)) < timedelta(seconds=5)  # noqa: TID251


def test_clock_cannot_be_frozen_outside_demo_mode(settings):
    settings.DEMO_MODE = False
    settings.DEMO_CLOCK = "frozen"
    assert abs(clock.now() - datetime.now(UTC)) < timedelta(seconds=5)  # noqa: TID251
