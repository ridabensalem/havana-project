"""Requirement R1. A number that could point at one guest is hidden, also from arithmetic."""

from datetime import datetime, time, timedelta
from typing import ClassVar

import pytest
from django.db.backends.postgresql.psycopg_any import DateTimeTZRange

from modules.access.models import Role
from modules.beds.models import Allocation, NightCount, WaitlistEntry
from modules.cases.models import Application, Case, Home, Tenancy
from modules.core import clock, rls
from modules.guests.models import Guest
from modules.kitchen.models import MealPlan
from testing import signed_in


@pytest.fixture(autouse=True)
def evening(monkeypatch):
    now = clock.now().replace(hour=18, minute=0, second=0, microsecond=0)
    monkeypatch.setattr(clock, "now", lambda: now)
    return now


@pytest.fixture
def nights(world, evening):
    """Guests for each of the last nights, the newest last. Everyone waited 40 minutes."""
    beds = {}

    def fill(numbers, *, site=None):
        site = site or world.here
        for back, number in enumerate(reversed(numbers), start=1):
            came = evening - timedelta(days=back)
            for place in range(number):
                key = (site.pk, place)
                if key not in beds:
                    beds[key] = world.bed(f"{place:02}", site=site)
                guest = world.guest(f"Guest {place}", site=site, waiting=False)
                with rls.system():
                    WaitlistEntry.objects.create(
                        site=site,
                        guest=guest,
                        fits=["men"],
                        since=came - timedelta(minutes=40),
                        closed_at=came,
                    )
                    Allocation.objects.create(
                        bed=beds[key],
                        guest=guest,
                        kind="stay",
                        period=DateTimeTZRange(came, came + timedelta(hours=14)),
                    )

    return fill


def read(world, role=Role.AUDITOR, period=7, **where):
    client = signed_in(world.staff(role, **where))
    return client.get(f"/api/v1/reports?nights={period}").json()["shelters"]


def one(world, slug="here", **options):
    return next(item for item in read(world, **options) if item["slug"] == slug)


def taken(shelter):
    return [column["beds"] for column in shelter["columns"]]


def test_numbers_of_a_week(world, nights, evening):
    nights([5, 6, 7, 8, 9, 10, 10])
    with rls.system():
        MealPlan.objects.create(site=world.here, date=evening.date() - timedelta(days=1), spare=3)
    found = one(world)
    assert taken(found) == [5, 6, 7, 8, 9, 10, 10]
    assert [column["dinners"] for column in found["columns"]] == [5, 6, 7, 8, 9, 10, 13]
    assert (found["beds"], found["percent"], found["dinners"]) == (10, 79, 58)
    assert found["wait"] == {"few_guests": False, "guests": 55, "minutes": 40}
    assert found["last"] == str(evening.date() - timedelta(days=1)), "tonight is not over"


def test_a_small_night_is_hidden_and_no_total_gives_it_away(world, nights):
    nights([6, 6, 6, 3, 6, 6, 6])
    found = one(world)
    assert taken(found) == [6, 6, 6, None, 6, 6, 6]
    assert found["columns"][3]["dinners"] is None
    assert (found["percent"], found["dinners"]) == (None, None)
    for period in (30, 90):
        found = one(world, period=period)
        assert taken(found)[-1] is None, "the week with that night is hidden too"
        assert (found["percent"], found["dinners"]) == (None, None)


def test_an_empty_night_is_not_hidden(world, nights):
    nights([0, 6, 6, 6, 6, 6, 6])
    assert taken(one(world)) == [0, 6, 6, 6, 6, 6, 6]


def test_four_are_hidden_and_five_are_not(world, nights):
    nights([4] * 7)
    nights([5] * 7, site=world.there)
    assert one(world)["no_numbers"] is True
    assert taken(one(world)) == [None] * 7
    assert taken(one(world, "there")) == [5] * 7


def test_few_guests_who_waited_are_hidden(world, nights):
    nights([6] * 7)
    with rls.system():
        keep = WaitlistEntry.objects.values_list("pk", flat=True)[:4]
        WaitlistEntry.objects.exclude(pk__in=list(keep)).delete()
    assert one(world)["wait"] == {"few_guests": True, "guests": None, "minutes": None}


def test_only_guests_who_got_a_bed_count_as_waited(world, nights, evening):
    nights([6] * 7)
    with rls.system():
        for number in range(3):
            guest = Guest.objects.create(organisation=world.ours, nickname=f"Left {number}")
            WaitlistEntry.objects.create(
                site=world.here,
                guest=guest,
                fits=["men"],
                since=evening - timedelta(days=3),
                closed_at=evening - timedelta(days=2),
            )
    assert one(world)["wait"]["guests"] == 42


@pytest.mark.parametrize(("period", "columns"), [(30, 5), (90, 13)])
def test_longer_reports_show_average_nights_of_weeks(world, nights, period, columns):
    nights([6, 6, 6, 6, 6, 6, 12])
    found = one(world, period=period)
    assert len(found["columns"]) == columns
    assert taken(found)[-1] == 7
    assert found["percent"] == round(100 * 48 / period / 12)


def test_other_periods_are_refused(world):
    client = signed_in(world.staff(Role.AUDITOR))
    assert client.get("/api/v1/reports?nights=1").status_code == 400


def test_managers_see_their_own_shelter_and_others_see_all(world):
    def slugs(role, **where):
        return {item["slug"] for item in read(world, role, **where)}

    assert slugs(Role.SHELTER_MANAGER) == {"here"}
    assert slugs(Role.SHELTER_MANAGER, site=world.there) == {"there"}
    assert slugs(Role.ORGANISATION_ADMIN) == slugs(Role.AUDITOR) == {"here", "there"}


def test_after_midnight_the_night_is_not_over(world, nights, monkeypatch, evening):
    nights([6] * 7)
    midnight = datetime.combine(evening.date(), time(1), evening.tzinfo)
    monkeypatch.setattr(clock, "now", lambda: midnight)
    assert one(world)["last"] == str(evening.date() - timedelta(days=2))


def test_a_deleted_night_count_is_used_instead_of_rows(world, nights, evening):
    nights([6] * 7)
    with rls.system():
        NightCount.objects.create(
            site=world.here, night=evening.date() - timedelta(days=1), beds=9, people=9, waits=[]
        )
    assert taken(one(world))[-1] == 9


@pytest.fixture
def move_in(world, evening):
    """Guests with a case plan who moved into a home so many days ago."""
    worker = world.staff(Role.CASE_WORKER)

    def move(ago, *, site=None, ended_ago=None, plan_days=30):
        site = site or world.here
        starts = evening.date() - timedelta(days=ago)
        guest = world.guest(f"Moved {ago}", site=site, waiting=False)
        with rls.system():
            home = Home.objects.create(
                organisation=world.ours, address="Invented Lane 1", people=1, floor=0,
                step_free=True, heating=True, rent_cents=48_000, free_from=starts,
                landlord="Invented Homes", added_by=worker,
            )  # fmt: skip
            case = Case.objects.create(
                organisation=world.ours,
                site=site,
                guest=guest,
                started_at=evening - timedelta(days=ago + plan_days),
            )
            row = Application.objects.create(
                case=case, home=home, sent_on=starts, answer="yes", answered_on=starts
            )
            Tenancy.objects.create(
                case=case, home=home, application=row, starts_on=starts, rent_cents=48_000,
                ended_on=None if ended_ago is None else evening.date() - timedelta(days=ended_ago),
            )  # fmt: skip

    return move


class TestHomes:
    HIDDEN: ClassVar = {"few_guests": True, "moved_in": None, "still_home": None, "days": None}

    def test_who_moved_in_and_who_is_still_home(self, world, move_in):
        for days in (20, 40, 60, 74, 80, 90, 100):
            move_in(200, plan_days=days)
        for _ in range(4):
            move_in(30, plan_days=74)
        move_in(300, ended_ago=250, plan_days=74)
        assert one(world)["homes"] == {
            "few_guests": False, "moved_in": 12, "still_home": 7, "days": 74,
        }  # fmt: skip

    def test_five_are_shown_and_four_are_hidden(self, world, move_in):
        for _ in range(4):
            move_in(30)
        assert one(world)["homes"] == self.HIDDEN
        move_in(30)
        assert one(world)["homes"]["moved_in"] == 5

    @pytest.mark.parametrize(("still", "others"), [(3, 6), (6, 3)])
    def test_no_rest_of_a_few_guests_can_be_worked_out(self, world, move_in, still, others):
        for _ in range(still):
            move_in(200)
        for _ in range(others):
            move_in(30)
        found = one(world)["homes"]
        assert (found["moved_in"], found["still_home"]) == (9, None)

    def test_everyone_or_nobody_points_at_nobody(self, world, move_in):
        for _ in range(5):
            move_in(200)
        assert one(world)["homes"]["still_home"] == 5
        for _ in range(5):
            move_in(30, site=world.there)
        assert one(world, "there")["homes"]["still_home"] == 0

    def test_only_the_last_12_months_and_nobody_who_moves_later(self, world, move_in):
        move_in(400)
        move_in(-3)
        assert one(world)["homes"] == {
            "few_guests": False, "moved_in": 0, "still_home": 0, "days": None,
        }  # fmt: skip

    def test_a_home_counts_for_the_shelter_of_the_case_plan(self, world, move_in):
        for _ in range(5):
            move_in(30, site=world.there)
        assert one(world)["homes"]["moved_in"] == 0
