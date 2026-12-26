"""Hard problem 3: the same guest is registered twice, with another spelling or alphabet.

`pytest -k proof_3 -s` prints the report. docs/results.md explains the numbers.
"""

from collections import Counter
from itertools import combinations

import pytest

from modules.core import rls
from modules.guests.api import Person, similar_guests
from modules.guests.duplicates import keys, reasons
from modules.guests.models import Guest, GuestAlias
from tests.duplicate_names import everyone, part, score


def _alphabets(a, b):
    return " and ".join(sorted({a.alphabet, b.alphabet}))


@pytest.mark.parametrize(
    ("unseen", "recall", "precision"),
    # A little below the measured numbers, so that a worse rule fails here.
    [(False, 0.88, 0.84), (True, 0.82, 0.78)],
)
def test_proof_3_duplicates(unseen, recall, precision):
    records = part(unseen=unseen)
    result = score(records, reasons)
    pairs, missed = Counter(), Counter()
    for a, b in combinations(records, 2):
        if a.line == b.line:
            pairs.update([f"kind {a.kind}", _alphabets(a, b)])
    for a, b in result.missed:
        missed.update([f"kind {a.kind}", _alphabets(a, b)])

    print(f"\n{'Unseen' if unseen else 'Tuning'} names: {len(records)} records")
    print(f"  duplicates found: {result.found} of {result.found + len(result.missed)}")
    print(f"  wrong warnings:   {len(result.wrong)} of {result.found + len(result.wrong)}")
    print(f"  records with a wrong warning: {result.disturbed} of {result.records}")
    for name, count in sorted(pairs.items()):
        print(f"  {name}: {count - missed[name]} of {count}")

    assert result.recall >= recall
    assert result.precision >= precision


def test_both_parts_are_large_enough_to_say_something():
    seen, unseen = part(unseen=False), part(unseen=True)
    assert not {item.line for item in seen} & {item.line for item in unseen}
    for records in (seen, unseen):
        assert len(records) > 150
        assert {"arabic", "cyrillic", "latin"} <= {item.alphabet for item in records}


def test_two_names_with_a_reason_always_share_a_key():
    """Otherwise the search would miss someone whom the rules know."""
    for a, b in combinations(everyone(), 2):
        if reasons(a.person, b.person):
            assert set(keys(a.person.names)) & set(keys(b.person.names)), (a.name, b.name)


class TestTheSearch:
    def find(self, world, name):
        with rls.system():
            found = similar_guests(world.ours.pk, Person((name,), None), but_not=None)
        return [item.nickname for item in found]

    def test_it_finds_exactly_what_the_rules_find(self, world):
        names = sorted({item.name for item in everyone()})
        with rls.system():
            Guest.objects.bulk_create(Guest(organisation=world.ours, nickname=n) for n in names)
        for name in ("Mohamed", "سامي", "Sergey", "Bob", "Rosa Lind", "Γιώργος", "Emlie"):
            wanted = [n for n in names if reasons(Person((name,), None), Person((n,), None))]
            assert sorted(self.find(world, name)) == wanted

    def test_a_new_name_is_found_at_once_and_the_old_one_no_longer(self, world):
        guest = world.guest("Marta")
        assert self.find(world, "Marta") == ["Marta"]
        with rls.system():
            Guest.objects.filter(pk=guest.pk).update(nickname="Viktor")
        assert self.find(world, "Viktor") == ["Viktor"]
        assert self.find(world, "Marta") == []

    def test_an_earlier_name_counts_until_it_is_deleted(self, world):
        guest = world.guest("Marta")
        assert self.find(world, "Viktor") == []
        with rls.system():
            alias = GuestAlias.objects.create(guest=guest, nickname="Viktor")
        assert self.find(world, "Viktor") == ["Marta"]
        with rls.system():
            alias.delete()
        assert self.find(world, "Viktor") == []

    def test_keys_of_older_rules_are_made_again(self, world):
        guest = world.guest("Marta")
        with rls.system():
            Guest.objects.filter(pk=guest.pk).update(name_keys=["old"], name_keys_version=0)
        assert self.find(world, "Marta") == ["Marta"]

    def test_never_from_another_organisation(self, world):
        world.guest("Marta", site=world.elsewhere)
        assert self.find(world, "Marta") == []
