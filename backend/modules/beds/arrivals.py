"""Who comes and who leaves tonight, and which steps are done."""

from collections import defaultdict
from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from django.db.models import Q
from django.http import Http404

from modules.access.api import Actor, SiteName, record
from modules.beds.models import STEPS, Allocation, Checklist, Direction, Kind, Source, WaitlistEntry
from modules.beds.selectors import Names, active, who_has_a_bed
from modules.core import clock, live, rls
from modules.guests import api as guests

# Someone whose hold ended stays on the list for a night. Then they probably went elsewhere.
STILL_COMING = timedelta(hours=12)
# Steps of someone who never checked in do not count for their next visit.
STEPS_COUNT_FOR = timedelta(days=1)

Row = Allocation | WaitlistEntry


def _is(who_id: UUID) -> Q:
    return Q(guest_id=who_id) | Q(household_id=who_id)


def _open(direction: Direction) -> Any:
    lists = Checklist.objects.filter(direction=direction, finished_at=None)
    if direction == Direction.IN:
        lists = lists.filter(changed_at__gt=clock.now() - STEPS_COUNT_FOR)
    return lists


def _steps(site: SiteName, direction: Direction, ids: Iterable[UUID]) -> dict[UUID, list[str]]:
    """Linked records can both have a list. Then a step counts if it is in one of them."""
    done: dict[UUID, set[str]] = defaultdict(set)
    ids = set(ids)
    rows = _open(direction).filter(Q(guest_id__in=ids) | Q(household_id__in=ids), site_id=site.id)
    for row in rows:
        done[row.who_id].update(row.steps)
    return {who: [step for step in STEPS[direction] if step in done[who]] for who in ids}


def _coming(site: SiteName, now: datetime) -> list[tuple[Row, Allocation | None]]:
    here = Allocation.objects.filter(bed__room__site_id=site.id).select_related("bed")
    holds = here.filter(kind=Kind.HOLD, cancelled_at=None)
    held = list(holds.filter(active(now)))
    since = now - STILL_COMING
    ended: dict[UUID, Allocation] = {}
    for row in holds.filter(period__endswith__lte=now, period__endswith__gt=since).order_by(
        "period"
    ):
        ended[row.who_id] = row  # The last one counts.
    later = here.filter(period__startswith__gt=since, cancelled_at=None, kind=Kind.STAY)
    came = {row.who_id: row.period.lower for row in later.order_by("period")}
    expected = list(
        WaitlistEntry.objects.filter(
            site_id=site.id, closed_at=None, expected_at__isnull=False
        ).order_by("expected_at", "id")
    )
    with rls.system():  # They may have found a bed at another shelter.
        have_bed = who_has_a_bed([*ended, *(entry.who_id for entry in expected)], now)
    waits_again = [
        row
        for who, row in ended.items()
        if who not in have_bed and (who not in came or came[who] < row.period.lower)
    ]
    rows = sorted([*waits_again, *held], key=lambda row: (row.period.upper, row.bed.label))
    listed = {row.who_id for row in rows}
    return [
        *((row, row) for row in rows),
        *((e, None) for e in expected if e.who_id not in listed and e.who_id not in have_bed),
    ]


def _food(answers: dict[UUID, tuple[list[str], bool]], guest_id: UUID | None) -> Any:
    """Empty for a family with one booking, because its members have their own needs."""
    if guest_id is None or guest_id not in answers:
        return None
    needs, agreed = answers[guest_id]
    return {"needs": needs, "agreed": agreed}


def shown(site: SiteName, stay_id: UUID | None) -> dict[str, Any]:
    now = clock.now()
    coming = _coming(site, now)
    today = now.astimezone(ZoneInfo(site.timezone)).date()
    stays = list(
        Allocation.objects.filter(
            active(now), Q(leaves_on__lte=today) | Q(pk=stay_id), bed__room__site_id=site.id
        )
        .filter(kind=Kind.STAY)
        .select_related("bed")
    )
    # Planned ones by bed, then the one that someone asked for.
    stays.sort(key=lambda row: (row.leaves_on is None, row.bed.label))
    names = Names([*(row for row, _ in coming), *stays])
    waits = {
        entry.who_id: entry
        for entry in WaitlistEntry.objects.filter(site_id=site.id, closed_at=None)
    }
    steps_in = _steps(site, Direction.IN, [row.who_id for row, _ in coming])
    steps_out = _steps(site, Direction.OUT, [row.who_id for row in stays])
    food = guests.food_answers(row.guest_id for row, _ in coming if row.guest_id)
    ended_beds = [hold.bed_id for _, hold in coming if hold and hold.period.upper <= now]
    taken = set(
        Allocation.objects.filter(active(now), bed_id__in=ended_beds).values_list(
            "bed_id", flat=True
        )
    )

    def arrival(row: Row, hold: Allocation | None) -> dict[str, Any]:
        entry = waits.get(row.who_id)
        ended = bool(hold and hold.period.upper <= now)
        has_bed = hold and not (ended and hold.bed_id in taken)
        return {
            "who": names.who(row),
            "hold": hold and hold.pk,
            "bed": hold.bed if hold and has_bed else None,
            "ends_at": hold and hold.period.upper,
            "hold_ended": ended,
            "by_van": bool(entry and entry.coming_by_van),
            "hold_minutes": 60 if entry and entry.source == Source.OUTREACH else 15,
            "expected_at": entry and entry.expected_at,
            "steps": steps_in[row.who_id],
            "food": _food(food, row.guest_id),
        }

    return {
        "site": {"slug": site.slug, "name": site.name, "timezone": site.timezone},
        "now": now,
        "check_in": [arrival(row, hold) for row, hold in coming],
        "check_out": [
            {
                "who": names.who(row),
                "stay": row.pk,
                "bed": row.bed,
                "since": row.period.lower,
                "leaves_on": row.leaves_on,
                "going_to": row.going_to or None,
                "steps": steps_out[row.who_id],
            }
            for row in stays
        ],
    }


def find_who(site: SiteName, who_id: UUID) -> tuple[UUID | None, UUID | None]:
    """The guest or the household, if they are at this shelter or were expected here."""
    for model, at_site in (
        (Allocation, {"bed__room__site_id": site.id}),
        (WaitlistEntry, {"site_id": site.id}),
    ):
        row = model._default_manager.filter(_is(who_id), **at_site).first()
        if row:
            return row.guest_id, row.household_id
    raise Http404


def save_step(
    actor: Actor, site: SiteName, who_id: UUID, *, direction: Direction, step: str, done: bool
) -> list[str]:
    guest_id, household_id = find_who(site, who_id)
    if guest_id:
        guests.lock_guest(guest_id)  # Two workers may tick two steps at the same time.
    mine = _open(direction).filter(_is(who_id), site_id=site.id)
    rows = list(mine.select_for_update().order_by("pk"))
    before = {item for row in rows for item in row.steps}
    now = clock.now()
    if done and step not in before:
        row = rows[0] if rows else Checklist(site_id=site.id, direction=direction)
        row.guest_id, row.household_id = guest_id, household_id
        row.steps, row.changed_at = [*row.steps, step], now
        row.save()
    elif not done:
        for row in rows:
            if step in row.steps:
                row.steps, row.changed_at = [item for item in row.steps if item != step], now
                row.save(update_fields=["steps", "changed_at"])
    if done != (step in before):
        live.announce("beds_changed", site.id)
        record(
            "step_done" if done else "step_undone",
            organisation_id=site.organisation_id,
            site_id=site.id,
            staff_id=actor.staff_id,
            guest_id=guest_id,
            household_id=household_id,
            reason=step,
        )
    return _steps(site, direction, [who_id])[who_id]


def save_food(
    actor: Actor, site: SiteName, who_id: UUID, *, needs: list[str], agreed: bool
) -> dict[str, Any]:
    guest_id, _ = find_who(site, who_id)
    if guest_id is None:
        raise Http404
    guests.lock_guest(guest_id)
    before = guests.food_answers([guest_id])
    today = clock.now().astimezone(ZoneInfo(site.timezone)).date()
    guests.answer_food_needs(guest_id, needs, agreed=agreed, today=today)
    after = guests.food_answers([guest_id])
    if before != after:
        record(
            "food_needs_saved",
            organisation_id=site.organisation_id,
            site_id=site.id,
            staff_id=actor.staff_id,
            guest_id=guest_id,
        )
    answer: dict[str, Any] = _food(after, guest_id)
    return answer
