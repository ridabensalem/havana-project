"""Requirement R2, at the API. The method itself is in test_proof_7_forecast."""

from datetime import timedelta

import pytest
from django.db.backends.postgresql.psycopg_any import DateTimeTZRange

from modules.access.api import Role, organisations
from modules.beds import api as beds
from modules.beds.models import Allocation, NightCount, WaitlistEntry
from modules.core import clock, rls
from testing import signed_in


@pytest.fixture(autouse=True)
def evening(monkeypatch):
    now = clock.now().replace(hour=18, minute=0, second=0, microsecond=0)
    monkeypatch.setattr(clock, "now", lambda: now)
    return now


def past(site, evening, numbers, waiting=0):
    with rls.system():
        NightCount.objects.bulk_create(
            NightCount(
                site=site,
                night=evening.date() - timedelta(days=back),
                beds=number,
                people=number,
                waiting=waiting,
            )
            for back, number in enumerate(reversed(numbers), start=1)
        )


def shown(world):
    client = signed_in(world.staff(Role.SHELTER_MANAGER))
    found = client.get("/api/v1/reports/next-nights").json()["shelters"]
    assert [one["slug"] for one in found] == ["here"], "only the shelter of this manager"
    return found[0]


def test_seven_nights_from_tonight_with_a_range(world, evening):
    past(world.here, evening, [20, 24, 22, 26, 21, 25, 23, 22] * 11)
    found = shown(world)
    assert [night["night"] for night in found["nights"]] == [
        str(evening.date() + timedelta(days=step)) for step in range(7)
    ]
    assert all(night["low"] <= night["likely"] <= night["high"] for night in found["nights"])
    assert found["uses_model"] == (found["model_error"] < found["same_night_error"])


def test_people_who_found_no_bed_count_as_demand(world, evening):
    past(world.here, evening, [30] * 90, waiting=6)
    assert {night["likely"] for night in shown(world)["nights"]} == {36}


def test_who_waited_is_counted_from_the_list(world, evening):
    """Someone in a bed, and a request that waits at every shelter, do not count."""
    past(world.here, evening, [30] * 89 + [0])
    with rls.system():
        NightCount.objects.filter(people=0).delete()
        since = evening - timedelta(days=1)
        for number, source in enumerate(["at_door", "waiting_list", "outreach"]):
            guest = world.guest(f"Waits {number}", waiting=False)
            WaitlistEntry.objects.create(
                site=world.here, guest=guest, fits=["men"], since=since, source=source
            )
        guest = world.guest("In bed", waiting=False)
        Allocation.objects.create(
            bed=world.bed("1-01"), guest=guest, kind="stay", period=DateTimeTZRange(since, None)
        )
        WaitlistEntry.objects.create(site=world.here, guest=guest, fits=["men"], since=since)
        site = next(
            one for found in organisations().values() for one in found if one.slug == "here"
        )
        night = evening.date() - timedelta(days=1)
        assert beds.nights(site, night, night)[night].waiting == 2


@pytest.mark.parametrize("few", [1, 4])
def test_a_night_with_few_people_hides_the_forecast(world, evening, few):
    """The same night last week would show exactly that night."""
    past(world.here, evening, [20] * 85 + [few] + [20] * 4)
    found = shown(world)
    assert (found["few_guests"], found["nights"], found["model_error"]) == (True, [], None)


def test_a_new_shelter_has_no_forecast_yet(world, evening):
    past(world.here, evening, [20] * 30)
    found = shown(world)
    assert (found["few_guests"], found["nights"]) == (False, [])


def test_a_few_people_here_tonight_stay_hidden(world, evening):
    past(world.here, evening, [0] * 20 + [20] * 70)
    for number in range(3):
        world.stay(f"Here {number}", world.bed(f"1-{number:02}"))
    assert shown(world)["few_guests"] is True
