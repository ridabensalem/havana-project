"""A cold night that the tests move by hand: the clock, the forecast and the messages."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from modules.core import clock, messages, rls
from modules.outreach import cold_night, weather
from modules.outreach.models import Team, TeamMember
from modules.outreach.weather import Reading
from testing import send, signed_in

FOUR = datetime(2026, 12, 25, 16, tzinfo=UTC)


def readings(*temperatures, start=FOUR):
    return [Reading(start + timedelta(hours=n), t) for n, t in enumerate(temperatures)]


@pytest.fixture
def moving(monkeypatch):
    class Moving:
        now = FOUR
        forecast = ()

        def readings(self, _):
            return list(self.forecast)

        def at(self, hour, minute=0):
            """An hour before noon is the next morning."""
            self.now = FOUR.replace(hour=0) + timedelta(days=hour < 12, hours=hour, minutes=minute)

    it = Moving()
    sent = messages.TestMessages()
    monkeypatch.setattr(clock, "now", lambda: it.now)
    monkeypatch.setattr(weather, "service", lambda: it)
    monkeypatch.setattr(messages, "service", lambda: sent)
    return it


def look(world):
    cold_night.look(str(world.ours.pk))


def put_in_team(user, organisation, name):
    with rls.system():
        team, _ = Team.objects.get_or_create(organisation=organisation, name=name)
        TeamMember.objects.create(staff=user, team=team)
    return team


class Outside:
    """The phone of one team."""

    def __init__(self, user):
        self.user, self.client, self.number = user, signed_in(user), 0

    def meets(self, name, place="Bus station", contact=None, wants_bed=True):
        self.number += 1
        now = clock.now()
        action = {
            **{"id": uuid4(), "contact": contact or uuid4(), "kind": "contact"},
            **{"number": self.number, "at": now, "met_at": now, "gave": ["blanket"]},
            **{"name": name, "place": place, "wants_bed": wants_bed},
        }
        body = {"staff": self.user.pk, "actions": [action]}
        answer = send(self.client, "POST", "sync/actions", body)
        assert answer.json()["results"][0]["result"] == "applied", answer.content
        return str(action["contact"])
