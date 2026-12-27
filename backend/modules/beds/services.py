"""Everything that changes a bed.

Locks are always taken in the same order, so that two workers never wait for each other:
beds by id, then the guest, then the allocation.
"""

from collections.abc import Collection
from datetime import datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.backends.postgresql.psycopg_any import DateTimeTZRange
from django.db.models import Q, QuerySet
from django.http import Http404

from modules.access.api import Actor, SiteName, record
from modules.beds.models import (
    STEPS_ABOUT_THE_BED,
    Allocation,
    Bed,
    BedState,
    Checklist,
    Kind,
    Source,
    WaitlistEntry,
)
from modules.beds.selectors import (
    BED_ROLES,
    active,
    allocations_of,
    beds_of,
    open_for_new_guests,
    other_free_beds,
)
from modules.core import clock, live, rls
from modules.core.errors import ApiError
from modules.guests import api as guests

HOLD_FOR = timedelta(minutes=15)
# Someone whom a team met outside still has to get here.
HOLD_FOR_OUTREACH = timedelta(hours=1)
RECORD_VIEW_EVERY = timedelta(minutes=15)
BEDS_CHANGED = "beds_changed"


def _lock_beds(actor: Actor, ids: Collection[UUID]) -> dict[UUID, Bed]:
    beds = {
        bed.pk: bed
        for bed in beds_of(actor)
        .select_related("room__site")
        .select_for_update(of=("self",))
        .filter(pk__in=ids)
        .order_by("pk")
    }
    if len(beds) != len(set(ids)):
        raise Http404
    return beds


def _find(actor: Actor, allocation_id: UUID) -> Allocation:
    allocation = allocations_of(actor).filter(pk=allocation_id).first()
    if allocation is None:
        raise Http404
    return allocation


def _lock_guest(guest_id: UUID | None, household_id: UUID | None) -> None:
    if guest_id:
        found = guests.lock_guest(guest_id)
    else:
        found = household_id is not None and guests.household_exists(household_id)
    if not found:
        raise Http404


def _refuse_if_not_ready(bed: Bed, guest_id: UUID | None, household_id: UUID | None) -> None:
    if bed.state != BedState.READY:
        raise ApiError(
            "bed_not_ready",
            "This bed is not ready.",
            status=409,
            details={
                "state": bed.state,
                "suggestions": other_free_beds(bed, guest_id, household_id),
            },
        )


def hold_time(guest_id: UUID | None, household_id: UUID | None) -> timedelta:
    who = Q(guest_id=guest_id) if guest_id else Q(household_id=household_id)
    asked = WaitlistEntry.objects.filter(who, source=Source.OUTREACH, closed_at=None)
    with rls.system():  # They may wait at another shelter too.
        return HOLD_FOR_OUTREACH if asked.exists() else HOLD_FOR


def _allocate(
    bed: Bed, kind: Kind, guest_id: UUID | None, household_id: UUID | None, now: datetime
) -> Allocation:
    """The database decides who gets the bed. We only explain its answer."""
    _refuse_if_not_ready(bed, guest_id, household_id)
    if not Bed.objects.filter(open_for_new_guests(), pk=bed.pk).exists():
        raise ApiError(
            "bed_not_ready",
            "The extra beds are closed.",
            status=409,
            details={
                "state": BedState.CLOSED,
                "suggestions": other_free_beds(bed, guest_id, household_id),
            },
        )
    until = now + hold_time(guest_id, household_id) if kind == Kind.HOLD else None
    try:
        with transaction.atomic():
            allocation = Allocation.objects.create(
                bed=bed,
                kind=kind,
                guest_id=guest_id,
                household_id=household_id,
                period=DateTimeTZRange(now, until),
            )
    except IntegrityError as error:
        rule = getattr(getattr(error.__cause__, "diag", None), "constraint_name", None)
        if rule == "bed_taken":
            raise ApiError(
                "bed_taken",
                "Someone else took this bed.",
                status=409,
                details={"suggestions": other_free_beds(bed, guest_id, household_id)},
            ) from None
        if rule == "guest_has_bed":
            raise ApiError("guest_has_bed", "This guest already has a bed.", status=409) from None
        raise
    if until:
        live.announce(BEDS_CHANGED, bed.room.site_id, at=until)
        _forget_bed_steps(allocation)
    return allocation


def _checklists(allocation: Allocation) -> QuerySet[Checklist]:
    who = allocation.who_id
    return Checklist.objects.filter(Q(guest_id=who) | Q(household_id=who), finished_at=None)


def _forget_bed_steps(allocation: Allocation) -> None:
    """A new bed must be shown again, and has another locker."""
    for item in _checklists(allocation).filter(steps__overlap=list(STEPS_ABOUT_THE_BED)):
        item.steps = [step for step in item.steps if step not in STEPS_ABOUT_THE_BED]
        item.save(update_fields=["steps"])


def _finish_steps(allocation: Allocation) -> None:
    """Both lists, because a tick that arrives late must not count for the next visit."""
    _checklists(allocation).update(finished_at=clock.now())


def note_choice(
    actor: Actor, bed_id: UUID, who: Allocation, *, first: UUID | None, why: str
) -> None:
    """Record why staff did not follow the first suggestion."""
    if first and first != bed_id:
        site = beds_of(actor).select_related("room__site").get(pk=bed_id).room.site
        record(
            "suggestion_not_followed",
            organisation_id=site.organisation_id,
            site_id=site.pk,
            staff_id=actor.staff_id,
            guest_id=who.guest_id,
            household_id=who.household_id,
            reason=why,
        )


def _end(allocation: Allocation, now: datetime) -> None:
    """End a stay now, or drop a hold."""
    start = allocation.period.lower
    if allocation.kind == Kind.STAY and start < now:
        allocation.period = DateTimeTZRange(start, now)
    else:
        # Also a stay that ends the moment it began, as when the demo clock stands still.
        # It never took the bed, and its period may not be empty.
        allocation.cancelled_at = now
        if allocation.kind == Kind.STAY:
            allocation.period = DateTimeTZRange(start, start + timedelta(microseconds=1))
    allocation.save(update_fields=["period", "cancelled_at"])


def _record(action: str, actor: Actor, allocation: Allocation, bed: Bed) -> None:
    """Every change is recorded for the auditor and announced to open boards."""
    live.announce(BEDS_CHANGED, bed.room.site_id)
    record(
        action,
        organisation_id=bed.room.site.organisation_id,
        site_id=bed.room.site_id,
        staff_id=actor.staff_id,
        guest_id=allocation.guest_id,
        household_id=allocation.household_id,
    )


def hold(
    actor: Actor, *, bed_id: UUID, guest_id: UUID | None = None, household_id: UUID | None = None
) -> Allocation:
    bed = _lock_beds(actor, [bed_id])[bed_id]
    _lock_guest(guest_id, household_id)
    allocation = _allocate(bed, Kind.HOLD, guest_id, household_id, clock.now())
    _record("bed_held", actor, allocation, bed)
    return allocation


def lock_beds_anywhere(actor: Actor, ids: Collection[UUID]) -> dict[UUID, Bed]:
    """Also beds at the other shelters of the organisation, but never at a protected one.

    Staff cannot see those beds, so the system asks the database instead of the person.
    """
    organisations = {held.organisation_id for held in actor.held if held.role in BED_ROLES}
    allowed = Q(room__site_id__in=actor.site_ids(*BED_ROLES)) | Q(
        room__site__organisation_id__in=organisations, room__site__protected=False
    )
    with rls.system():
        beds = {
            bed.pk: bed
            for bed in Bed.objects.select_related("room__site")
            .select_for_update(of=("self",))
            .filter(allowed, pk__in=ids)
            .order_by("pk")
        }
    if len(beds) != len(set(ids)):
        raise Http404
    return beds


def hold_for(actor: Actor, beds: dict[UUID, Bed], guest_ids: dict[UUID, UUID]) -> datetime | None:
    """Hold several locked beds at once, guest by bed: all of them or none.

    Answers with the moment when the first hold ends.
    """
    now = clock.now()
    ends = []
    with rls.system():
        for bed_id, bed in beds.items():
            allocation = _allocate(bed, Kind.HOLD, guest_ids[bed_id], None, now)
            _record("bed_held", actor, allocation, bed)
            ends.append(allocation.period.upper)
    return min(ends, default=None)


def _lock_allocation(actor: Actor, allocation_id: UUID, *more_beds: UUID) -> tuple[Allocation, Bed]:
    found = _find(actor, allocation_id)
    beds = _lock_beds(actor, [found.bed_id, *more_beds])
    if found.guest_id:
        guests.lock_guest(found.guest_id)
    allocation = Allocation.objects.select_for_update().get(pk=allocation_id)
    return allocation, beds[allocation.bed_id]


def release(actor: Actor, hold_id: UUID) -> None:
    allocation, bed = _lock_allocation(actor, hold_id)
    if allocation.kind == Kind.STAY:
        raise ApiError("already_checked_in", "This guest has checked in.", status=409)
    now = clock.now()
    if allocation.cancelled_at is None and allocation.period.upper > now:
        _end(allocation, now)
        _record("hold_released", actor, allocation, bed)


def check_in(actor: Actor, hold_id: UUID) -> Allocation:
    allocation, bed = _lock_allocation(actor, hold_id)
    if allocation.kind == Kind.STAY:
        raise ApiError("already_checked_in", "This guest has checked in.", status=409)
    if allocation.cancelled_at is not None:
        raise ApiError("hold_released", "This bed is no longer held.", status=409)
    now = clock.now()
    who = (allocation.guest_id, allocation.household_id)
    if allocation.period.upper > now:
        _refuse_if_not_ready(bed, *who)
        allocation.kind = Kind.STAY
        allocation.period = DateTimeTZRange(now, None)
        allocation.save(update_fields=["kind", "period"])
    else:
        # Another worker may have checked in this guest a moment ago.
        in_bed = Q(guest_id=allocation.who_id) | Q(household_id=allocation.who_id)
        if Allocation.objects.filter(active(now), in_bed, bed=bed, kind=Kind.STAY).exists():
            raise ApiError("already_checked_in", "This guest has checked in.", status=409)
        allocation = _allocate(bed, Kind.STAY, *who, now)
    with rls.system():  # They may have waited at another shelter.
        WaitlistEntry.objects.filter(
            Q(guest_id=who[0]) if who[0] else Q(household_id=who[1]), closed_at=None
        ).update(closed_at=now)
    _finish_steps(allocation)
    _record("checked_in", actor, allocation, bed)
    return allocation


def _to_cleaning(bed: Bed) -> None:
    if bed.state == BedState.READY:
        bed.state = BedState.CLEANING
        bed.save(update_fields=["state"])


def _is_over(allocation: Allocation) -> bool:
    return allocation.cancelled_at is not None or allocation.period.upper is not None


def check_out(actor: Actor, stay_id: UUID, *, destination: str) -> Allocation:
    allocation, bed = _lock_allocation(actor, stay_id)
    if allocation.kind != Kind.STAY:
        raise ApiError("not_checked_in", "This guest has not checked in.", status=409)
    if not _is_over(allocation):
        allocation.going_to = destination
        allocation.save(update_fields=["going_to"])
        _end(allocation, clock.now())
        _to_cleaning(bed)
        _finish_steps(allocation)
        if allocation.guest_id:
            zone = ZoneInfo(bed.room.site.timezone)
            guests.end_stay(allocation.guest_id, clock.now().astimezone(zone).date())
        _record("checked_out", actor, allocation, bed)
    return allocation


def move(actor: Actor, kind: Kind, allocation_id: UUID, *, bed_id: UUID) -> Allocation:
    """Give a guest another bed. If the new bed is refused, the old one stays as it was."""
    old, old_bed = _lock_allocation(actor, allocation_id, bed_id)
    new_bed = _lock_beds(actor, [bed_id])[bed_id]
    if old.kind != kind:
        raise ApiError("changed_meanwhile", "This changed. Look again.", status=409)
    if old_bed.pk == new_bed.pk:
        raise ApiError("same_bed", "The guest already has this bed.", status=409)
    now = clock.now()
    if kind == Kind.STAY and _is_over(old):
        raise ApiError("stay_ended", "This guest has checked out.", status=409)
    if old.cancelled_at is not None:
        raise ApiError("hold_released", "This bed is no longer held.", status=409)
    if kind == Kind.STAY or old.period.upper > now:
        _end(old, now)
    if kind == Kind.STAY:
        _to_cleaning(old_bed)
    allocation = _allocate(new_bed, kind, old.guest_id, old.household_id, now)
    if kind == Kind.STAY:
        allocation.leaves_on, allocation.going_to = old.leaves_on, old.going_to
        allocation.save(update_fields=["leaves_on", "going_to"])
        _forget_bed_steps(allocation)
    _record("guest_moved", actor, allocation, new_bed)
    return allocation


def mark_ready(actor: Actor, bed_id: UUID) -> None:
    bed = _lock_beds(actor, [bed_id])[bed_id]
    if bed.state == BedState.CLOSED:
        raise ApiError("bed_closed", "An admin must open this bed first.", status=409)
    if bed.state == BedState.CLEANING:
        bed.state = BedState.READY
        bed.save(update_fields=["state"])
        site = bed.room.site
        live.announce(BEDS_CHANGED, site.pk)
        record(
            "bed_ready",
            organisation_id=site.organisation_id,
            site_id=site.pk,
            staff_id=actor.staff_id,
        )


def note_view(actor: Actor, site: SiteName, what: str) -> None:
    """These screens refresh themselves, so one record covers a while of watching."""
    key = f"{what}-viewed:{actor.staff_id}:{site.id}"
    if cache.add(key, 1, timeout=int(RECORD_VIEW_EVERY.total_seconds())):
        record(
            f"{what}_viewed",
            organisation_id=site.organisation_id,
            site_id=site.id,
            staff_id=actor.staff_id,
        )
