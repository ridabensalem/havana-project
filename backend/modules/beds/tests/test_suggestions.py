from dataclasses import replace

import pytest

from modules.beds.suggestions import Place, Reason, Wishes, suggest

BED = Place(bed="1", label="1", room="Room 1", room_name="Room 1", site="here", kind="men")
SAMI = Wishes(fits=frozenset({"men"}))


def codes(found):
    return [reason.code for reason in found]


def test_a_room_that_does_not_suit_is_never_suggested():
    places = [replace(BED, bed=kind, kind=kind) for kind in ("men", "women", "family", "step_free")]
    assert [item.beds[0].bed for item in suggest(places, SAMI)] == ["men"]


def test_nothing_is_suggested_before_someone_asked_which_rooms_suit():
    assert suggest([BED], Wishes(fits=frozenset())) == []


def test_step_free_is_a_fixed_rule():
    places = [BED, replace(BED, bed="2", room="Room 5", kind="step_free")]
    wishes = Wishes(fits=frozenset({"men"}), needs=("step_free",))
    [only] = suggest(places, wishes)
    assert only.beds[0].bed == "2"
    assert codes(only.good) == ["step_free"]


def test_what_someone_needs_decides_the_order_and_is_a_reason():
    lower, upper = replace(BED, bed="low", bunk="lower"), replace(BED, bed="up", bunk="upper")
    unknown = replace(BED, bed="?")
    found = suggest([upper, unknown, lower], replace(SAMI, needs=("lower_bunk",)))
    assert [item.beds[0].bed for item in found] == ["low", "?", "up"]
    assert [codes(item.good) for item in found] == [["lower_bunk"], [], []]
    assert [codes(item.bad) for item in found] == [[], ["bunk_not_recorded"], ["upper_bunk"]]


@pytest.mark.parametrize("need", ["quiet_spot", "medicine_fridge", "pet", "interpreter"])
def test_a_need_that_is_not_recorded_is_said_openly(need):
    [found] = suggest([replace(BED, bunk="lower")], replace(SAMI, needs=(need,)))
    assert codes(found.bad) == [f"{need}_not_recorded"]


def test_an_unknown_bunk_is_said_even_if_nobody_asked():
    assert codes(suggest([BED], SAMI)[0].bad) == ["bunk_not_recorded"]


def test_a_bed_being_cleaned_comes_last_and_says_why():
    found = suggest([replace(BED, bed="dirty", cleaning=True), BED], SAMI)
    assert [item.beds[0].bed for item in found] == ["1", "dirty"]
    assert codes(found[1].bad) == ["cleaning", "bunk_not_recorded"]


def test_another_shelter_gives_one_bed_and_its_distance():
    far = [
        replace(BED, bed=f"far{n}", label=str(n), site="far", room="far", minutes_away=25)
        for n in range(4)
    ]
    found = suggest([*far, BED], SAMI)
    assert [item.beds[0].bed for item in found] == ["1", "far0"]
    assert Reason("minutes_away", 25) in found[1].bad


def test_never_more_than_three():
    assert len(suggest([replace(BED, bed=str(n), label=str(n)) for n in range(9)], SAMI)) == 3


class TestFamily:
    WISHES = Wishes(fits=frozenset({"men"}), people=3)

    def room(self, name, beds, **more):
        return [
            replace(BED, bed=f"{name}-{n}", label=f"{name}-{n}", room=name, kind="family", **more)
            for n in range(beds)
        ]

    def test_everyone_gets_a_bed_in_one_room(self):
        found = suggest([BED, *self.room("small", 2), *self.room("big", 4)], self.WISHES)
        assert [[bed.bed for bed in item.beds] for item in found] == [["big-0", "big-1", "big-2"]]
        assert codes(found[0].good) == ["family_together"]

    def test_someone_whose_family_has_a_bed_sleeps_near_them(self):
        places = [*self.room("far", 1), *self.room("theirs", 1)]
        wishes = Wishes(fits=frozenset({"family"}), family_room="theirs")
        assert [item.beds[0].room for item in suggest(places, wishes)] == ["theirs", "far"]

    def test_a_bed_being_cleaned_does_not_count(self):
        assert suggest(self.room("big", 3, cleaning=True), self.WISHES) == []
