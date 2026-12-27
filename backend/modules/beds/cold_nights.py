"""Extra beds, and what a cold night needs to know about beds.

Call it as the system, after the caller checked who is asking.
"""

from collections import Counter
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from django.db.models import Count, Q

from modules.access.api import Actor, SiteName, record
from modules.beds.models import (
    Allocation,
    Bed,
    BedState,
    ExtraSpace,
    Kind,
    Room,
    RoomKind,
    Source,
    WaitlistEntry,
)
from modules.beds.selectors import active, free_beds, who_has_a_bed
from modules.beds.services import BEDS_CHANGED
from modules.core import clock, live
from modules.core.errors import ApiError
from modules.guests import api as guests


@dataclass(frozen=True)
class ExtraBeds:
    place: str
    at_most: int
    ready: int
    taken: int
    on_board: bool


@dataclass(frozen=True)
class ShelterBeds:
    # Regular beds only.
    free: int
    extra: ExtraBeds | None
    # Someone waits here, and no regular bed that suits them is left.
    needs_extra: bool

    @property
    def for_a_ride(self) -> int:
        """Beds that staff can give tonight."""
        extra = self.extra
        return self.free + (max(extra.ready - extra.taken, 0) if extra and extra.on_board else 0)


def _taken(site_ids: Collection[str]) -> Counter[str]:
    rows = Allocation.objects.filter(
        active(clock.now()), bed__room__site_id__in=site_ids, bed__room__kind=RoomKind.EXTRA
    )
    return Counter(str(site_id) for site_id in rows.values_list("bed__room__site_id", flat=True))


def beds_tonight(site_ids: Collection[str]) -> dict[str, ShelterBeds]:
    free: dict[str, set[str]] = {site_id: set() for site_id in site_ids}
    counts: Counter[str] = Counter()
    regular = free_beds().filter(room__site_id__in=site_ids).exclude(room__kind=RoomKind.EXTRA)
    rows = regular.order_by().values_list("room__site_id", "room__kind").annotate(Count("id"))
    for site_id, kind, number in rows:
        free[str(site_id)].add(kind)
        counts[str(site_id)] += number
    taken = _taken(site_ids)
    spaces = {str(item.pk): item for item in ExtraSpace.objects.filter(site_id__in=site_ids)}

    # Families never sleep in the hall, so extra beds do not help them.
    waiting = list(
        WaitlistEntry.objects.filter(
            site_id__in=site_ids, closed_at=None, guest__isnull=False
        ).values_list("site_id", "guest_id", "fits")
    )
    have_bed = who_has_a_bed([guest_id for _, guest_id, _ in waiting], clock.now())
    without = {
        str(site_id)
        for site_id, guest_id, fits in waiting
        if guest_id not in have_bed
        and not (free[str(site_id)] & set(fits) if fits else free[str(site_id)])
    }

    def extra(site_id: str) -> ExtraBeds | None:
        space = spaces.get(site_id)
        if space is None:
            return None
        return ExtraBeds(space.place, space.at_most, space.ready, taken[site_id], space.on_board)

    return {
        site_id: ShelterBeds(counts[site_id], extra(site_id), site_id in without)
        for site_id in site_ids
    }


def had_a_bed(asked: Mapping[UUID, datetime], at: datetime) -> set[UUID]:
    """Who has a bed at this moment, or slept in one after they asked."""
    rows = Allocation.objects.filter(
        Q(guest_id__in=asked) | Q(household_id__in=asked),
        cancelled_at=None,
        kind=Kind.STAY,
        period__startswith__lte=at,
    )
    slept = {
        row.who_id
        for row in rows
        if row.period.upper is None or row.period.upper > asked[row.who_id]
    }
    return slept | who_has_a_bed(asked, at)


@dataclass(frozen=True)
class Waiter:
    who: UUID
    since: datetime
    people: int


def waiters_at(site_ids: Collection[str], at: datetime) -> list[Waiter]:
    """Everyone who was on a waiting list at this moment, each guest or family once."""
    rows = WaitlistEntry.objects.filter(
        Q(since=None) | Q(since__lte=at), Q(closed_at=None) | Q(closed_at__gt=at)
    ).filter(site_id__in=site_ids)
    first: dict[UUID, datetime] = {}
    for row in rows:
        since = row.since or at
        first[row.who_id] = min(since, first.get(row.who_id, since))
    sizes = {
        key: max(size.adults + size.children, 1)
        for key, size in guests.households([key for key in first]).items()
    }
    return [Waiter(who, since, sizes.get(who, 1)) for who, since in first.items()]


def expect(guest_ids: Collection[UUID], site_id: UUID, at: datetime | None) -> None:
    """A team brings them. The shelter sees when, and the others no longer expect them."""
    entries = WaitlistEntry.objects.filter(
        guest_id__in=guest_ids, source=Source.OUTREACH, closed_at=None
    )
    changed = set(entries.values_list("site_id", flat=True))
    entries.update(coming_by_van=False, expected_at=None)
    if at:
        entries.filter(site_id=site_id).update(coming_by_van=True, expected_at=at)
    for one in changed:
        live.announce(BEDS_CHANGED, one)


def _space(site_id: str) -> ExtraSpace:
    space = ExtraSpace.objects.select_for_update().filter(site_id=site_id).first()
    if space is None:
        raise ApiError("no_extra_space", "This shelter has no space for extra beds.", status=409)
    return space


def _lay_out(space: ExtraSpace) -> None:
    """As many beds as are ready. Someone in one of them keeps it."""
    if space.room is None:
        names = set(Room.objects.filter(site_id=space.pk).values_list("name", flat=True))
        name, number = space.place, 1
        while name in names:
            number += 1
            name = f"{space.place} {number}"
        space.room = Room.objects.create(site_id=space.pk, name=name, kind=RoomKind.EXTRA)
    beds = {bed.label: bed for bed in Bed.objects.select_for_update().filter(room=space.room)}
    elsewhere = Bed.objects.filter(room__site_id=space.pk).exclude(room=space.room)
    first = "X" if elsewhere.filter(label__startswith="E-").exists() else "E"
    labels = [f"{first}-{number:02}" for number in range(1, space.at_most + 1)]
    for label in labels:
        if label not in beds:
            beds[label] = Bed.objects.create(room=space.room, label=label, state=BedState.CLOSED)
    taken = set(
        Allocation.objects.filter(active(clock.now()), bed__room=space.room).values_list(
            "bed_id", flat=True
        )
    )
    left = space.ready - len(taken)
    for label in sorted(beds):
        bed = beds[label]
        if bed.pk in taken:
            continue
        state = BedState.READY if left > 0 else BedState.CLOSED
        left -= 1
        if bed.state != state:
            bed.state = state
            bed.save(update_fields=["state"])


def _changed(action: str, actor: Actor, site: SiteName) -> None:
    live.announce(BEDS_CHANGED, site.id)
    record(action, organisation_id=site.organisation_id, site_id=site.id, staff_id=actor.staff_id)


def count_extra_beds(actor: Actor, site: SiteName, ready: int) -> None:
    space = _space(site.id)
    if ready > space.at_most:
        raise ApiError(
            "too_many",
            "There is no space for so many.",
            status=409,
            details={"at_most": space.at_most},
        )
    if ready < _taken([site.id])[site.id]:
        raise ApiError("beds_taken", "More guests than that sleep there.", status=409)
    space.ready = ready
    if space.on_board:
        _lay_out(space)
    space.save()
    _changed("extra_beds_counted", actor, site)


def show_extra_beds(actor: Actor, site: SiteName) -> None:
    space = _space(site.id)
    if space.ready == 0:
        raise ApiError("none_ready", "Count the extra beds first.", status=409)
    if space.on_board:
        return
    _lay_out(space)
    space.on_board = True
    space.save()
    _changed("extra_beds_shown", actor, site)


def close_extra_beds(site: SiteName, actor: Actor | None = None) -> None:
    """No new guest gets one. Whoever sleeps there, or has one held, keeps it.

    With `actor` the beds are put away too. The end of a plan leaves them standing.
    """
    space = ExtraSpace.objects.select_for_update().filter(site_id=site.id).first()
    if space is None or not (space.on_board or space.ready):
        return
    space.on_board = False
    if actor:
        space.ready = 0
    space.save(update_fields=["on_board", "ready"])
    if actor:
        _changed("extra_beds_closed", actor, site)
    else:
        live.announce(BEDS_CHANGED, site.id)
