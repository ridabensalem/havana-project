"""Hard problem 6: a forecast that moves around the limit must not switch the plan on and off."""

from datetime import timedelta
from random import Random

from modules.access.api import Role
from modules.core import messages, rls
from modules.outreach import cold_night, weather
from modules.outreach.cold_night import CLOSE, OPEN, Night, Rule, decide
from modules.outreach.models import Alert, ColdPlan
from tests.cold import FOUR, readings

RULE = Rule()


class TestTheRule:
    def test_it_opens_at_the_limit_and_not_above(self):
        assert decide(readings(-2, -4.9), None, FOUR, RULE) is None
        assert decide(readings(-2, -5), None, FOUR, RULE) == OPEN

    def test_it_looks_half_a_day_ahead_and_not_further(self):
        assert decide(readings(*[0] * 12, -5), None, FOUR, RULE) == OPEN
        assert decide(readings(*[0] * 13, -5), None, FOUR, RULE) is None

    def test_between_the_two_limits_nothing_changes(self):
        night = Night(opened_at=FOUR - timedelta(hours=8))
        assert decide(readings(-4.9, -4, -3, -2), night, FOUR, RULE) is None

    def test_it_closes_above_the_second_limit(self):
        night = Night(opened_at=FOUR - timedelta(hours=8))
        assert decide(readings(-1.9, -1, 0), night, FOUR, RULE) == CLOSE

    def test_not_while_it_gets_colder_again_soon(self):
        night = Night(opened_at=FOUR - timedelta(hours=8))
        assert decide(readings(-1.9, -1, -2.5), night, FOUR, RULE) is None
        assert decide(readings(-1, -1, -1, -1, -1, -5), night, FOUR, RULE) is None

    def test_not_before_the_shortest_time(self):
        night = Night(opened_at=FOUR - RULE.at_least + timedelta(minutes=1))
        assert decide(readings(3, 3, 3), night, FOUR, RULE) is None

    def test_what_a_person_decided_wins(self):
        until = FOUR + timedelta(hours=1)
        assert decide(readings(-9), None, FOUR, RULE, closed_until=until) is None
        assert decide(readings(-9, -9), None, until, RULE, closed_until=until) == OPEN
        by_hand = Night(opened_at=FOUR - timedelta(hours=8), open_until=until)
        assert decide(readings(5, 5, 5), by_hand, FOUR, RULE) is None

    def test_without_a_forecast_nothing_changes(self):
        assert decide([], None, FOUR, RULE) is None
        assert decide([], Night(opened_at=FOUR - timedelta(days=2)), FOUR, RULE) is None


def plans():
    with rls.system():
        return list(ColdPlan.objects.order_by("opened_at"))


def test_proof_6_cold_plan(world, moving, django_capture_on_commit_callbacks):
    """80 forecasts in 40 hours. Each moves up to 0.8 degrees around the limit."""
    on_duty = [
        world.staff(role)
        for role in (Role.INTAKE_WORKER, Role.SHELTER_MANAGER, Role.OUTREACH_WORKER)
    ]
    world.staff(Role.AUDITOR)
    random = Random(6)  # noqa: S311
    curve = [-3, -4, -4.6, -4.9, -5, -5.1, -5, -4.9, -5, -5.2, -5, -4.8, -4, -3, -2.2, -1.9]
    curve += [-1, 0, 1, 1, 0, 0, 1, 1, 2, 2, 2, 2, 2, 2, 2, 2] * 3
    crossed, was = 0, False
    for step in range(80):
        moving.now = FOUR + timedelta(minutes=30 * step)
        moving.forecast = readings(*[t + random.uniform(-0.8, 0.8) for t in curve])
        ahead = [r.temperature for r in moving.forecast if moving.now <= r.at]
        is_cold = min(ahead[:12]) <= -5
        crossed, was = crossed + (is_cold != was), is_cold
        with django_capture_on_commit_callbacks(execute=True):
            cold_night.look(str(world.ours.pk))
            cold_night.look(str(world.ours.pk))  # A job that runs twice changes nothing.
    assert crossed > 3, "This forecast must move around the limit, or it proves nothing."

    [plan] = plans()
    assert plan.closed_at
    assert plan.closed_at - plan.opened_at >= RULE.at_least
    with rls.system():
        told = list(Alert.objects.filter(kind=OPEN).values_list("staff_id", flat=True))
    assert sorted(told) == sorted(user.pk for user in on_duty)
    opened = [to for to, kind in messages.service().sent if kind == "cold_plan_open"]
    assert sorted(opened) == sorted(user.pk for user in on_duty)


def test_two_jobs_at_the_same_time_open_one_plan(committed_world, moving):
    from concurrent.futures import ThreadPoolExecutor

    from django.db import connection

    committed_world.staff(Role.INTAKE_WORKER)
    moving.forecast = readings(-9)

    def look(_):
        try:
            cold_night.look(str(committed_world.ours.pk))
        finally:
            connection.close()

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(look, range(8)))
    assert len(plans()) == 1
    assert len(messages.service().sent) == 1


def test_a_broken_weather_service_changes_nothing(world, moving, monkeypatch):
    moving.forecast = readings(-9)
    cold_night.look(str(world.ours.pk))

    def broken(_):
        raise weather.NoForecastError

    monkeypatch.setattr(moving, "readings", broken)
    cold_night.look(str(world.ours.pk))
    assert [plan.closed_at for plan in plans()] == [None]
