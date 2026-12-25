from datetime import timedelta

import pytest

from modules.access.api import Role
from modules.core import clock
from testing import signed_in


@pytest.fixture
def intake(world):
    return signed_in(world.staff(Role.INTAKE_WORKER))


@pytest.fixture
def later(monkeypatch):
    """Moves the clock. No job runs meanwhile."""
    start = clock.now()

    def move(**time_passed):
        now = start + timedelta(**time_passed)
        monkeypatch.setattr(clock, "now", lambda: now)
        return now

    move(seconds=0)
    return move
