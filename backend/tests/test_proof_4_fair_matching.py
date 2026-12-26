"""Hard problem 4: suggesting beds must be fair.

One test for each fixed rule, then a comparison of groups of guests over invented evenings.
`pytest -k proof_4 -s` prints the comparison. docs/results.md explains it.
"""

from dataclasses import replace
from datetime import timedelta

import pytest

from modules.access.models import Role
from modules.beds.offers import Waiter, offer
from modules.beds.suggestions import Place, Wishes, suggest
from modules.core import rls
from modules.guests.api import keep_apart
from modules.guests.models import Guest
from testing import send, signed_in
from tests.evenings import FIVE, compare, evening

EVENINGS = 3_000
MEN = Place(bed="1", label="1", room="r1", room_name="Room 1", site="here", kind="men")
SAMI = Wishes(fits=frozenset({"men"}))
# As many points as a bed can have.
BEST = {"bunk": "lower", "near_toilets": True, "quiet": True, "same_language": "Arabic"}


def beds(found):
    return [place.bed for item in found for place in item.beds]


class TestFixedRules:
    """No number of points makes up for a broken rule."""

    @pytest.mark.parametrize("state", ["closed", "taken"])
    def test_proof_4_fair_matching_a_bed_must_be_there(self, world, state):
        bed = world.bed("1-01", state="closed" if state == "closed" else "ready")
        if state == "taken":
            world.stay("Kofi", bed)
        world.bed("1-02")
        dana = signed_in(world.staff(Role.INTAKE_WORKER))
        form = {"site": "here", "fits": ["men"]}
        found = send(dana, "POST", "bed-suggestions", form).json()["suggestions"]
        assert [item["beds"][0]["label"] for item in found] == ["1-02"]

    def test_proof_4_fair_matching_room_type(self):
        assert suggest([replace(MEN, kind="women", **BEST)], SAMI) == []

    def test_proof_4_fair_matching_accessibility(self):
        step_free = replace(MEN, bed="5", room="r5", kind="step_free", bunk="upper")
        found = suggest([replace(MEN, **BEST), step_free], replace(SAMI, needs=("step_free",)))
        assert beds(found) == ["5"]

    def test_proof_4_fair_matching_family_together(self):
        family = replace(MEN, kind="family")
        split = [replace(family, bed=str(n), room=f"r{n}", **BEST) for n in range(3)]
        assert suggest(split, Wishes(frozenset({"family"}), people=3)) == []
        one_room = [replace(family, bed=str(n)) for n in range(3)]
        assert len(beds(suggest(one_room, Wishes(frozenset({"family"}), people=3)))) == 3

    def test_proof_4_fair_matching_safety(self, world):
        kofi, sami = world.stay("Kofi", world.bed("1-01")), world.guest("Sami")
        world.bed("1-02")
        dana = signed_in(world.staff(Role.INTAKE_WORKER))
        form = {"site": "here", "guest": sami.pk, "fits": ["men"]}
        assert send(dana, "POST", "bed-suggestions", form).json()["suggestions"]
        keep_apart(kofi.pk, sami.pk)
        assert send(dana, "POST", "bed-suggestions", form).json()["suggestions"] == []

    def test_proof_4_fair_matching_offer_does_not_know_language_or_age(self, world):
        """The order of the offers stays the same when only these change."""
        guests = [world.guest(name) for name in ("One", "Two", "Three")]
        world.bed("1-01")
        dana = signed_in(world.staff(Role.INTAKE_WORKER))

        def order():
            return dana.get("/api/v1/sites/here/board").json()["rooms"][0]["offer"]

        before = order()
        with rls.system():
            for guest, year in zip(guests, (1940, 1980, 2006), strict=True):
                Guest.objects.filter(pk=guest.pk).update(birth_year=year, speaks="Tigrinya")
        assert order() == before


def without_step_free_first(room, kind, waiting):
    """The order before step 14."""
    known = [
        replace(item, fits=item.fits | {"step_free"}, step_free=False)
        if item.step_free and item.fits
        else replace(item, step_free=False)
        for item in waiting
    ]
    return offer(room, kind, known)


GROUPS = {
    "room that suits": lambda person: person.room,
    "needs no stairs": lambda person: "yes" if person.step_free else "no",
    "needs a lower bunk": lambda person: "yes" if "lower_bunk" in person.needs else "no",
    "language": lambda person: person.language,
    "age": lambda person: person.age,
    "age, of those who can use stairs": lambda person: "-" if person.step_free else person.age,
    "came by": lambda person: person.source,
}


def test_proof_4_fair_matching():
    people = [person for seed in range(EVENINGS) for person in evening(seed)]
    before = [p for seed in range(EVENINGS) for p in evening(seed, without_step_free_first)]
    found = {name: compare(people, group) for name, group in GROUPS.items()}
    old = {name: compare(before, group) for name, group in GROUPS.items()}

    print(f"\n{EVENINGS} invented evenings, {len(people)} people")
    print(f"{'':34}{'':14}people  got a bed  (old order)  needs met  minutes")
    for name, results in found.items():
        for group, result in results.items():
            print(
                f"{name:34}{group:14}{result.people:6}{result.got_a_bed:11.1%}"
                f"{old[name][group].got_a_bed:13.1%}{result.needs_met:11.0%}{result.minutes:9.0f}"
            )

    def gap(name):
        shares = [item.got_a_bed for group, item in found[name].items() if group != "-"]
        return max(shares) - min(shares)

    # These must not matter for getting a bed. What is left is chance.
    assert gap("language") < 0.04
    assert gap("age, of those who can use stairs") < 0.04
    # And this rule must help those it is for.
    yes = "needs no stairs"
    assert found[yes]["yes"].got_a_bed > old[yes]["yes"].got_a_bed + 0.03


def test_the_longest_wait_counts_only_between_people_who_came_the_same_way():
    """Known and drawn in the design: someone new at the door comes before the list."""
    fits = frozenset({"men"})
    listed = Waiter("listed", fits, source="waiting_list", since=FIVE)
    new = Waiter("new", fits, source="at_door", since=FIVE + timedelta(hours=5))
    assert [item.who for item in offer("r1", "men", [listed, new])] == ["new", "listed"]
