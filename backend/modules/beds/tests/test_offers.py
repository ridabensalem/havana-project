"""Who is offered a bed that became free. The rules one by one."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

from modules.beds.offers import Waiter, offer

SIX = datetime(2026, 12, 25, 18, tzinfo=UTC)
SAMI = Waiter("sami", frozenset({"men", "step_free"}), source="at_door", since=SIX)


def order(waiting, kind="men", room="Room 1"):
    return [item.who for item in offer(room, kind, waiting)]


def test_only_people_whom_the_room_suits():
    mina = Waiter("mina", frozenset({"women"}), source="at_door", since=SIX)
    assert order([mina, SAMI]) == ["sami"]


def test_someone_who_was_not_asked_yet_is_offered_every_room():
    assert order([replace(SAMI, fits=frozenset())], "women") == ["sami"]


def test_the_door_first_then_outreach_then_the_list():
    waiting = [
        replace(SAMI, who=source or "nobody knows", source=source)
        for source in ("", "waiting_list", "outreach", "at_door")
    ]
    assert order(waiting) == ["at_door", "outreach", "waiting_list", "nobody knows"]


def test_then_whoever_waits_longest():
    waiting = [
        replace(SAMI, who="unknown", since=None),
        replace(SAMI, who="late", since=SIX + timedelta(minutes=1)),
        SAMI,
    ]
    assert order(waiting) == ["sami", "late", "unknown"]


def test_someone_who_cannot_use_stairs_is_first_for_a_step_free_bed():
    needs = Waiter("needs", frozenset({"men"}), step_free=True, source="waiting_list", since=SIX)
    assert order([SAMI, needs], "step_free") == ["needs", "sami"]


def test_and_last_for_any_other_bed_but_staff_can_still_choose_them():
    needs = replace(SAMI, who="needs", step_free=True)
    late = replace(SAMI, since=None)
    assert order([needs, late], "men") == ["sami", "needs"]


def test_never_a_room_with_someone_they_are_kept_apart_from():
    apart = replace(SAMI, apart_from=frozenset({"Room 1"}))
    assert order([apart]) == []
    assert order([apart], room="Room 2") == ["sami"]
