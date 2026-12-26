"""Which beds suit someone, with reasons for and against. A plain function, and staff decide.

Fixed rules first, then points. docs/results.md compares what groups of guests get.
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, replace

AT_MOST = 3
REASONS_FOR = 3


@dataclass(frozen=True)
class Reason:
    code: str
    value: int | str | None = None


@dataclass(frozen=True)
class Place:
    """A bed that is free, or will be after cleaning."""

    bed: str
    label: str
    room: str
    room_name: str
    site: str
    kind: str
    # Empty or false: nobody recorded it.
    bunk: str = ""
    near_toilets: bool = False
    quiet: bool = False
    cleaning: bool = False
    # For another shelter only. 0 if nobody measured it.
    minutes_away: int | None = None
    same_language: str = ""
    stayed_before: bool = False
    # Someone sleeps in this room from whom they are kept apart. Nobody learns who or why.
    apart: bool = False


@dataclass(frozen=True)
class Wishes:
    # Kinds of room. Empty means that nobody has asked, so there is nothing to suggest.
    fits: frozenset[str]
    needs: tuple[str, ...] = ()
    # How many people need a bed, all in one room.
    people: int = 1
    # The room where the family already sleeps.
    family_room: str | None = None


@dataclass(frozen=True)
class Suggestion:
    beds: tuple[Place, ...]
    good: tuple[Reason, ...]
    bad: tuple[Reason, ...]
    score: int


def _suits(place: Place, wishes: Wishes) -> bool:
    """The fixed rules. A bed that breaks one is never suggested."""
    return not place.apart and _is_right_kind(place, wishes)


def _is_right_kind(place: Place, wishes: Wishes) -> bool:
    if wishes.people > 1:
        return place.kind == "family" and not place.cleaning
    if "step_free" in wishes.needs:
        return place.kind == "step_free"
    return place.kind in wishes.fits


def _not_recorded(wishes: Wishes) -> list[Reason]:
    """Needs that the system knows nothing about yet. Staff must check these."""
    known = {"lower_bunk", "step_free", "quiet_spot"}
    return [Reason(f"{need}_not_recorded") for need in wishes.needs if need not in known]


def _far(place: Place) -> list[Reason]:
    if place.minutes_away is None:
        return []
    if place.minutes_away == 0:
        return [Reason("another_shelter")]
    return [Reason("minutes_away", place.minutes_away)]


def _one(place: Place, wishes: Wishes) -> Suggestion:
    good: list[Reason] = []
    bad: list[Reason] = []
    score = 0

    def plus(points: int, code: str, value: str | None = None) -> None:
        nonlocal score
        score += points
        good.append(Reason(code, value))

    def minus(points: int, *reasons: Reason) -> None:
        nonlocal score
        score -= points * bool(reasons)
        bad.extend(reasons)

    needs = wishes.needs
    if wishes.family_room:
        if place.room == wishes.family_room:
            plus(6, "family_room")
        else:
            minus(6, Reason("not_family_room"))
    if "step_free" in needs:
        plus(3, "step_free")
    if place.cleaning:
        minus(4, Reason("cleaning"))
    if place.bunk == "lower":
        plus(3 if "lower_bunk" in needs else 1, "lower_bunk")
    elif place.bunk == "upper":
        minus(3 if "lower_bunk" in needs else 0, Reason("upper_bunk"))
    else:
        minus(1 if "lower_bunk" in needs else 0, Reason("bunk_not_recorded"))
    if place.near_toilets:
        plus(1, "near_toilets")
    if place.quiet:
        plus(3 if "quiet_spot" in needs else 1, "quiet_spot")
    elif "quiet_spot" in needs:
        minus(1, Reason("quiet_spot_not_recorded"))
    if place.same_language:
        plus(1, "same_language", place.same_language)
    if place.stayed_before:
        plus(1, "stayed_before")
    minus(2, *_far(place))
    minus(0, *_not_recorded(wishes))
    return Suggestion((place,), tuple(good[:REASONS_FOR]), tuple(bad), score)


def _left_out(places: Iterable[Place], wishes: Wishes) -> tuple[Reason, ...]:
    """So that staff do not choose the room by hand. Never for another shelter: that would
    tell that someone is there."""
    rooms = {
        place.room_name
        for place in places
        if place.apart and place.minutes_away is None and _is_right_kind(place, wishes)
    }
    return tuple(Reason("room_left_out", room) for room in sorted(rooms))


def _together(places: list[Place], wishes: Wishes) -> Iterable[Suggestion]:
    rooms: dict[str, list[Place]] = defaultdict(list)
    for place in places:
        rooms[place.room].append(place)
    for beds in rooms.values():
        if len(beds) >= wishes.people:
            chosen = tuple(sorted(beds, key=lambda bed: bed.label)[: wishes.people])
            far = _far(beds[0])
            bunks = () if all(bed.bunk for bed in chosen) else (Reason("bunks_not_recorded"),)
            bad = (*far, *bunks, *_not_recorded(wishes))
            # A room that is just big enough leaves the larger one for a larger family.
            score = wishes.people - len(beds) - 100 * len(far)
            yield Suggestion(chosen, (Reason("family_together"),), bad, score)


def suggest(places: Iterable[Place], wishes: Wishes) -> list[Suggestion]:
    """The best first, at most three, and at most one at each other shelter."""
    places = list(places)
    suitable = [place for place in places if _suits(place, wishes)]
    if wishes.people > 1:
        found = list(_together(suitable, wishes))
    else:
        found = [_one(place, wishes) for place in suitable]
    found.sort(key=lambda item: (-item.score, item.beds[0].label))
    result: list[Suggestion] = []
    seen: set[str] = set()
    for item in found:
        first = item.beds[0]
        if first.minutes_away is not None:
            if first.site in seen:
                continue
            seen.add(first.site)
        result.append(item)
    left_out = _left_out(places, wishes)
    if result and left_out:
        result[0] = replace(result[0], bad=(*result[0].bad, *left_out))
    return result[:AT_MOST]
