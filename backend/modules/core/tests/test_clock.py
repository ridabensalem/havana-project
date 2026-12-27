from datetime import UTC, datetime, timedelta

import pytest

from modules.core import clock


def test_frozen_demo_clock_always_shows_the_demo_evening(settings):
    settings.DEMO_MODE = True
    settings.DEMO_CLOCK = "frozen"
    assert clock.now() == datetime(2026, 12, 25, 18, 40, tzinfo=UTC)


@pytest.mark.parametrize(
    ("real", "shown"),
    [("09:00:00", "18:40:00"), ("09:59:59", "19:39:59"), ("10:00:00", "18:40:00")],
)
def test_running_demo_clock_starts_the_evening_again_each_hour(settings, monkeypatch, real, shown):
    settings.DEMO_MODE = True
    settings.DEMO_CLOCK = "running"
    settings.DEMO_ROUND_MINUTES = 60
    moment = datetime.fromisoformat(f"2027-05-04T{real}+00:00")
    monkeypatch.setattr(clock, "real_now", lambda: moment)
    assert clock.now() == datetime.fromisoformat(f"2026-12-25T{shown}+00:00")


def test_clock_cannot_be_frozen_outside_demo_mode(settings):
    settings.DEMO_MODE = False
    settings.DEMO_CLOCK = "frozen"
    assert abs(clock.now() - datetime.now(UTC)) < timedelta(seconds=5)  # noqa: TID251
