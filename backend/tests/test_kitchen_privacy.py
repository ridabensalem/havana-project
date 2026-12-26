"""What the kitchen may never learn. These tests came before the code that they protect."""

import pytest
from django.core.management import call_command
from django.db import connection

from modules.access.api import Role, load_actor
from modules.core import rls
from modules.guests.models import Consent, Guest, Household
from modules.kitchen.models import Batch, Item, MealPlan, StockMovement
from testing import send, signed_in
from tests.test_every_role_every_endpoint import TABLE, kitchen_example

KITCHEN = [key for key, who in TABLE.items() if Role.KITCHEN_LEAD in who and len(who) == 2]
NEEDS = ["no_pork", "vegetarian", "diabetes", "no_nuts", "soft_food"]


def house(world, people, needs=(), *, agreed=True):
    """So many guests in bed. The first ones have these needs."""
    guests = [world.stay(f"Quillon{n}", world.bed(f"9-{n:02}")) for n in range(people)]
    for guest, mine in zip(guests, needs, strict=False):
        ask(world, guest, mine, agreed=agreed)
    return guests


def ask(world, guest, needs, *, agreed):
    desk = signed_in(world.staff(Role.INTAKE_WORKER))
    body = {"site": "here", "needs": list(needs), "agreed": agreed}
    answer = send(desk, "PUT", f"arrivals/{guest.pk}/food-needs", body)
    assert answer.status_code == 200, answer.content


def kitchen(world):
    cook = signed_in(world.staff(Role.KITCHEN_LEAD))
    answer = cook.get("/api/v1/sites/here/kitchen")
    assert answer.status_code == 200, answer.content
    return answer.json()


def test_there_are_kitchen_endpoints_to_check():
    assert len(KITCHEN) >= 6


@pytest.mark.parametrize("role", [Role.KITCHEN_LEAD, Role.SHELTER_MANAGER])
@pytest.mark.parametrize(("method", "route"), KITCHEN)
def test_no_answer_holds_a_guest_name_or_id(world, method, route, role):
    """Every answer to the kitchen is searched for every guest and family in the database."""
    house(world, 12, [NEEDS, NEEDS])
    with rls.system():
        family = Household.objects.create(organisation=world.ours, name="Quillonsons", adults=2)
        Guest.objects.update(legal_name="Invented Legalname", household=family)
        secrets = {"quillon", "legalname"}
        for model in (Guest, Household, Consent):
            secrets |= {str(key) for key in model.objects.values_list("pk", flat=True)}
    client = signed_in(world.staff(role))
    address, body = kitchen_example(world, method, route)
    answer = send(client, method, address, body)
    assert answer.status_code in (200, 201, 204), answer.content
    text = answer.content.decode().lower()
    assert [secret for secret in secrets if secret in text] == []


def test_the_demo_evening_shows_no_guest_either(client, db, settings):
    settings.DEMO_MODE = True
    call_command("seed_demo")
    send(client, "POST", "demo/login", {"persona": "tomas"})
    with rls.system():
        names = set(Guest.objects.values_list("nickname", flat=True))
        names |= set(Household.objects.values_list("name", flat=True))
        ids = {str(key) for key in Guest.objects.values_list("pk", flat=True)}
    for address in ("kitchen", "deliveries", "deliveries?all=true"):
        text = client.get(f"/api/v1/sites/harbour-street/{address}").content.decode()
        assert len(text) > 200
        assert [name for name in names if f'"{name}"' in text] == []
        assert [key for key in ids if key in text] == []


def test_the_database_gives_the_kitchen_no_guests(world):
    house(world, 2, [["no_nuts"]])
    cook = world.staff(Role.KITCHEN_LEAD)
    with rls.acting(load_actor(cook).context()), connection.cursor() as cursor:
        for table in ("guests_guest", "guests_household", "guests_consent", "beds_allocation"):
            cursor.execute(f"SELECT count(*) FROM {table}")  # noqa: S608 Names from this test.
            assert cursor.fetchone() == (0,), table


class TestFewGuests:
    """With few guests, a number would say who has the need."""

    def test_nine_guests_give_no_numbers(self, world):
        house(world, 9, [NEEDS] * 9)
        needs = kitchen(world)["food_needs"]
        assert needs == {"few_guests": True, "counts": None}

    def test_the_answer_is_the_same_if_nobody_has_a_need(self, world):
        house(world, 9)
        assert kitchen(world)["food_needs"] == {"few_guests": True, "counts": None}

    def test_ten_guests_give_numbers(self, world):
        house(world, 10, [["no_nuts"], ["no_nuts", "soft_food"]])
        needs = kitchen(world)["food_needs"]
        assert not needs["few_guests"]
        assert {row["need"]: row["guests"] for row in needs["counts"]} == {
            "no_nuts": 2,
            "soft_food": 1,
        }

    def test_an_empty_house(self, world):
        assert kitchen(world)["food_needs"] == {"few_guests": True, "counts": None}


class TestAgreement:
    def counts(self, world):
        return {row["need"]: row["guests"] for row in kitchen(world)["food_needs"]["counts"]}

    def test_without_a_yes_nothing_is_counted(self, world):
        house(world, 10, [["no_pork"]], agreed=False)
        assert self.counts(world) == {}

    def test_the_newest_answer_counts(self, world):
        [guest, *_] = house(world, 10, [["no_pork"]])
        assert self.counts(world) == {"no_pork": 1}
        ask(world, guest, ["no_pork"], agreed=False)
        assert self.counts(world) == {}

    def test_a_yes_ends_when_the_guest_leaves(self, world):
        [guest, *_] = house(world, 11, [["no_pork"]])
        desk = signed_in(world.staff(Role.INTAKE_WORKER))
        [stay] = world.allocations(guest=guest)
        body = {"destination": "not_said"}
        assert send(desk, "POST", f"stays/{stay.pk}/check-out", body).status_code == 200
        assert self.counts(world) == {}
        with rls.system():
            assert Consent.objects.get(guest=guest).ends_on is not None

    def test_only_guests_of_this_shelter_count(self, world):
        house(world, 10)
        other = world.stay("Other", world.bed("1", site=world.there))
        desk = signed_in(world.staff(Role.INTAKE_WORKER, site=world.there))
        body = {"site": "there", "needs": ["no_nuts"], "agreed": True}
        assert send(desk, "PUT", f"arrivals/{other.pk}/food-needs", body).status_code == 200
        assert self.counts(world) == {}


def test_another_shelter_cannot_see_or_change_this_kitchen(world):
    addresses = [(key, kitchen_example(world, *key)) for key in KITCHEN]
    stranger = signed_in(world.staff(Role.KITCHEN_LEAD, site=world.there))
    for (method, _), (address, body) in addresses:
        assert send(stranger, method, address, body).status_code == 404, address


def test_the_database_repeats_who_may_see_stock(world):
    cook = signed_in(world.staff(Role.KITCHEN_LEAD))
    send(cook, *kitchen_example(world, "POST", "sites/<slug:slug>/deliveries", ask=True))
    send(cook, "PATCH", "sites/here/meal-plans/" + kitchen(world)["today"], {"spare": 1})
    tables = (Item, Batch, StockMovement, MealPlan)

    def seen(role, site):
        with rls.acting(load_actor(world.staff(role, site=site)).context()):
            return [model.objects.count() for model in tables]

    assert seen(Role.KITCHEN_LEAD, world.here) == [1, 1, 1, 1]
    assert seen(Role.SHELTER_MANAGER, world.here) == [1, 1, 1, 1]
    assert seen(Role.KITCHEN_LEAD, world.there) == [0, 0, 0, 0]
    assert seen(Role.INTAKE_WORKER, world.here) == [0, 0, 0, 0]
