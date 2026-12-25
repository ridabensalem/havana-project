import pytest
from django.db import IntegrityError, transaction

from modules.access.api import Role, load_actor
from modules.core import clock, rls
from modules.outreach.models import ColdPlan
from testing import signed_in

CURRENT = "/api/v1/cold-plans/current"


def plan(world, organisation=None, **more):
    with rls.system():
        return ColdPlan.objects.create(
            organisation_id=(organisation or world.ours).pk,
            opened_at=clock.now(),
            lowest_temperature=-7,
            lowest_at=clock.now(),
            **more,
        )


def test_demo_plan_has_the_facts_of_the_design(db, client, settings):
    settings.DEMO_MODE, settings.DEMO_CLOCK = True, "frozen"
    client.post("/api/v1/demo/reset")
    client.post("/api/v1/demo/login", {"persona": "dana"}, content_type="application/json")
    assert client.get(CURRENT).json() == {
        "plan": {
            "opened_at": "2026-12-25T16:00:00Z",
            "lowest_temperature": -7.0,
            "lowest_at": "2026-12-26T02:00:00Z",
        }
    }


def test_no_plan_on_a_mild_night(world):
    plan(world, closed_at=clock.now())
    assert signed_in(world.staff(Role.INTAKE_WORKER)).get(CURRENT).json() == {"plan": None}


def test_a_plan_of_another_organisation_is_not_shown(world):
    plan(world, world.theirs)
    user = world.staff(Role.SHELTER_MANAGER)
    assert signed_in(user).get(CURRENT).json() == {"plan": None}
    with rls.acting(load_actor(user).context()):
        assert ColdPlan.objects.count() == 0


def test_one_plan_is_open_at_a_time(world):
    plan(world, closed_at=clock.now())
    plan(world)
    with pytest.raises(IntegrityError), transaction.atomic():
        plan(world)
