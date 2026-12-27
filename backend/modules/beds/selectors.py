from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from django.db.models import Case, Count, Exists, F, IntegerField, OuterRef, Q, QuerySet, When

from modules.access.api import Actor, Role, SiteName, other_sites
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
from modules.beds.offers import Waiter, offer
from modules.core import clock, rls
from modules.guests import api as guests

# Who works with beds and sees who sleeps where.
BED_ROLES = (Role.INTAKE_WORKER, Role.SHELTER_MANAGER)


def active(now: datetime) -> Q:
    return Q(cancelled_at__isnull=True, period__contains=now)


def beds_of(actor: Actor) -> QuerySet[Bed]:
    return Bed.objects.filter(room__site_id__in=actor.site_ids(*BED_ROLES))


def allocations_of(actor: Actor) -> QuerySet[Allocation]:
    return Allocation.objects.filter(bed__room__site_id__in=actor.site_ids(*BED_ROLES))


def open_for_new_guests() -> Q:
    """Extra beds count only while a manager shows them on the bed board."""
    return ~Q(room__kind=RoomKind.EXTRA) | Q(room__extra_space__on_board=True)


def free_beds() -> QuerySet[Bed]:
    taken = Allocation.objects.filter(active(clock.now()), bed=OuterRef("pk"))
    return Bed.objects.filter(open_for_new_guests(), ~Exists(taken), state=BedState.READY)


def other_free_beds(
    bed: Bed, guest_id: UUID | None, household_id: UUID | None
) -> list[dict[str, Any]]:
    """Up to three free beds at the same shelter, in a kind of room that suits the guest."""
    who = Q(guest_id=guest_id) if guest_id else Q(household_id=household_id)
    waiting = WaitlistEntry.objects.filter(who, site_id=bed.room.site_id, closed_at=None).first()
    kinds = waiting.fits if waiting else [bed.room.kind]
    same_kind_first = Case(When(room__kind=bed.room.kind, then=0), default=1)
    found = (
        free_beds()
        .filter(room__site_id=bed.room.site_id, room__kind__in=kinds)
        .exclude(pk=bed.pk)
        .select_related("room")
        .order_by(same_kind_first, "label")[:3]
    )
    return [
        {"bed": str(item.pk), "label": item.label, "room": item.room.name, "kind": item.room.kind}
        for item in found
    ]


def who_has_a_bed(ids: Iterable[UUID | None], now: datetime) -> set[UUID]:
    """Which of these guests and households have a held bed or a stay."""
    wanted = {item for item in ids if item}
    rows = Allocation.objects.filter(active(now)).filter(
        Q(guest_id__in=wanted) | Q(household_id__in=wanted)
    )
    return {
        who
        for pair in rows.values_list("guest_id", "household_id")
        for who in pair
        if who is not None
    }


def _status(bed: Bed, allocation: Allocation | None) -> str:
    if allocation:
        return "held" if allocation.kind == Kind.HOLD else "occupied"
    return "free" if bed.state == BedState.READY else bed.state


class Names:
    def __init__(self, rows: Iterable[Allocation | WaitlistEntry]) -> None:
        rows = list(rows)
        self.guests = guests.nicknames(row.guest_id for row in rows if row.guest_id)
        self.households = guests.households(row.household_id for row in rows if row.household_id)

    def who(self, row: Allocation | WaitlistEntry) -> dict[str, Any]:
        if row.household_id:
            name = self.households[row.household_id].name
            return {"type": "household", "id": row.household_id, "name": name}
        assert row.guest_id  # noqa: S101 The database guarantees one of the two.
        return {"type": "guest", "id": row.guest_id, "name": self.guests[row.guest_id]}


def _waiting(site: SiteName, now: datetime) -> list[WaitlistEntry]:
    """Someone with a held bed comes back by themselves when the hold ends."""
    door_first = Case(
        *(When(source=source, then=place) for place, source in enumerate(Source.values)),
        default=len(Source.values),
        output_field=IntegerField(),
    )
    entries = list(
        WaitlistEntry.objects.filter(site_id=site.id, closed_at=None).order_by(
            door_first, F("since").asc(nulls_last=True), "id"
        )
    )
    with rls.system():  # The bed may be at another shelter, where staff here see nothing.
        have_bed = who_has_a_bed([entry.guest_id or entry.household_id for entry in entries], now)
    # Two linked records can both have an entry. The first one counts.
    first = {entry.guest_id or entry.household_id: entry for entry in reversed(entries)}
    return [
        entry
        for entry in entries
        if first[entry.guest_id or entry.household_id] is entry
        and (entry.guest_id or entry.household_id) not in have_bed
    ]


def _other_shelters(site: SiteName) -> list[dict[str, Any]]:
    """Only a name and a number leave the other shelters. The system counts, not the person."""
    shelters = other_sites(site.id)
    with rls.system():
        free = dict(
            free_beds()
            .filter(room__site_id__in=[item.id for item in shelters])
            .order_by()
            .values_list("room__site_id")
            .annotate(Count("id"))
        )
    return [
        {
            "name": item.name,
            "protected": item.protected,
            "free": free.get(UUID(item.id), 0),
        }
        for item in shelters
    ]


def _waiters(
    waiting: list[WaitlistEntry], allocations: Iterable[Allocation], rooms: dict[UUID, UUID]
) -> list[Waiter]:
    """What decides the order of the offers. Runs as the system: a family has members at
    other shelters, and nobody may read who is kept apart."""
    ids = [entry.who_id for entry in waiting]
    with rls.system():
        no_stairs = guests.who_needs_no_stairs(ids)
        apart = guests.kept_apart(ids)
    sleeps_in: dict[UUID, set[str]] = defaultdict(set)
    for row in allocations:
        sleeps_in[row.who_id].add(str(rooms[row.bed_id]))
    return [
        Waiter(
            who=entry.who_id,
            fits=frozenset(entry.fits),
            step_free=entry.who_id in no_stairs,
            source=entry.source,
            since=entry.since,
            apart_from=frozenset().union(*(sleeps_in.get(one, ()) for one in apart[entry.who_id])),
        )
        for entry in waiting
    ]


def _without_closed_extra_beds(
    site: SiteName, rooms: list[Room], beds: list[Bed], allocations: dict[UUID, Allocation]
) -> list[Bed]:
    """After the cold night only the extra beds with someone in them are left."""
    extra = {room.pk for room in rooms if room.kind == RoomKind.EXTRA}
    on_board = ExtraSpace.objects.filter(site_id=site.id, on_board=True).exists()
    return [
        bed
        for bed in beds
        if bed.room_id not in extra
        or bed.pk in allocations
        or (on_board and bed.state != BedState.CLOSED)
    ]


def board(site: SiteName) -> dict[str, Any]:
    now = clock.now()
    rooms = list(Room.objects.filter(site_id=site.id).order_by("name"))
    beds = list(Bed.objects.filter(room__in=rooms).order_by("label"))
    allocations = {
        item.bed_id: item for item in Allocation.objects.filter(active(now), bed__in=beds)
    }
    beds = _without_closed_extra_beds(site, rooms, beds, allocations)
    filled = {bed.room_id for bed in beds}
    rooms = [room for room in rooms if room.kind != RoomKind.EXTRA or room.pk in filled]
    waiting = _waiting(site, now)
    names = Names([*allocations.values(), *waiting])
    waiters = _waiters(waiting, allocations.values(), {bed.pk: bed.room_id for bed in beds})
    no_stairs = {item.who for item in waiters if item.step_free}
    families = {entry.household_id for entry in waiting if entry.household_id}
    counts: Counter[str] = Counter()

    def show(bed: Bed) -> dict[str, Any]:
        allocation = allocations.get(bed.pk)
        status = _status(bed, allocation)
        counts[status] += 1
        return {
            "id": bed.pk,
            "label": bed.label,
            "status": status,
            "closed_reason": bed.closed_reason,
            "allocation": allocation
            and {
                "id": allocation.pk,
                "who": names.who(allocation),
                "since": allocation.period.lower,
                "ends_at": allocation.period.upper,
            },
        }

    def wait(entry: WaitlistEntry) -> dict[str, Any]:
        household = names.households.get(entry.household_id) if entry.household_id else None
        return {
            "who": names.who(entry),
            "adults": household and household.adults,
            "children": household and household.children,
            "fits": entry.fits,
            "source": entry.source or None,
            "since": entry.since,
            "coming_by_van": entry.coming_by_van,
            "needs_no_stairs": entry.who_id in no_stairs,
        }

    shown = [
        {
            "name": room.name,
            "kind": room.kind,
            "beds": [show(bed) for bed in beds if bed.room_id == room.pk],
            "offer": [
                item.who
                for item in offer(
                    str(room.pk),
                    room.kind,
                    # A family stays together, and never in the hall.
                    [one for one in waiters if one.who not in families]
                    if room.kind == RoomKind.EXTRA
                    else waiters,
                )
            ],
        }
        for room in rooms
    ]
    statuses = ("free", "held", "occupied", "cleaning", "closed")
    return {
        "site": {"slug": site.slug, "name": site.name, "timezone": site.timezone},
        "now": now,
        "counts": {"all": len(beds), **{status: counts[status] for status in statuses}},
        "rooms": shown,
        "waiting": [wait(entry) for entry in waiting],
        "other_shelters": _other_shelters(site),
    }


@dataclass(frozen=True)
class Stay:
    bed: str
    since: datetime
    until: datetime | None


def stays_at(site_id: UUID | str) -> dict[UUID, Stay]:
    """The newest stay of each guest at one shelter. Moving to another bed is the same stay.

    Call it as the system, and show only what the person asking may know.
    """
    rows = Allocation.objects.filter(
        bed__room__site_id=site_id, kind=Kind.STAY, cancelled_at=None, guest__isnull=False
    ).select_related("bed")
    stays: dict[UUID, Stay] = {}
    for row in rows.order_by("period"):
        before = stays.get(row.who_id)
        same = before and before.until == row.period.lower
        since = before.since if before and same else row.period.lower
        stays[row.who_id] = Stay(bed=row.bed.label, since=since, until=row.period.upper)
    return stays


@dataclass(frozen=True)
class Tonight:
    """How many people eat here. The ids are only for counting, never for the kitchen."""

    guests_in: int
    expected: int
    guest_ids: frozenset[UUID]


def tonight(site_id: UUID | str) -> Tonight:
    """People with a bed now, and those whose held bed waits for them. Call it as the system.

    A family has one booking for several beds. A small child may sleep with a parent, so the
    number of people counts, unless there are more beds than people we know of.
    """
    rows = Allocation.objects.filter(active(clock.now()), bed__room__site_id=site_id)
    guests_in = expected = 0
    single: set[UUID] = set()
    families: dict[UUID, Counter[str]] = {}
    for guest_id, household_id, kind in rows.values_list("guest_id", "household_id", "kind"):
        if household_id:
            families.setdefault(household_id, Counter())[kind] += 1
            continue
        single.add(guest_id)
        if kind == Kind.STAY:
            guests_in += 1
        else:
            expected += 1
    for household_id, size in guests.households(families).items():
        held, stays = families[household_id][Kind.HOLD], families[household_id][Kind.STAY]
        people = max(size.adults + size.children, held + stays)
        guests_in += stays if held else people
        expected += people - stays if held else 0
    return Tonight(guests_in, expected, frozenset(single))
