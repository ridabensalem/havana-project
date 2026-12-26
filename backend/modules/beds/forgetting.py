"""What this module knows about one guest, and how it forgets them. Only for the system.

`who` is a guest or a household, as everywhere in this module.
"""

from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from django.db.models import Q

from modules.access.api import SiteName
from modules.beds.models import Allocation, Checklist, Kind, WaitlistEntry
from modules.beds.nights import keep_numbers
from modules.beds.selectors import active
from modules.beds.services import BEDS_CHANGED
from modules.core import clock, live

# The longest report. Older nights are in no report, so nobody needs their numbers.
NIGHTS_IN_REPORTS = 90


@dataclass(frozen=True)
class Found:
    who_id: UUID
    is_household: bool
    bed: str | None  # Where they sleep now, at this shelter
    since: datetime | None
    last_night: datetime | None


def _is(ids: Collection[UUID]) -> Q:
    return Q(guest_id__in=ids) | Q(household_id__in=ids)


def find_here(site: SiteName, ids: Collection[UUID]) -> list[Found]:
    """Those of these guests who are or were at this shelter, or on its waiting list."""
    now = clock.now()
    rows: dict[UUID, list[Allocation]] = {}
    stays = Allocation.objects.filter(
        _is(ids), bed__room__site_id=site.id, cancelled_at=None
    ).select_related("bed")
    for row in stays.order_by("period"):
        rows.setdefault(row.who_id, []).append(row)
    families = set(
        WaitlistEntry.objects.filter(household_id__in=ids).values_list("household_id", flat=True)
    ) | {row.household_id for found in rows.values() for row in found if row.household_id}
    listed = WaitlistEntry.objects.filter(_is(ids), site_id=site.id)
    known = set(rows) | {entry.who_id for entry in listed}
    result = []
    for who_id in known:
        slept = [row for row in rows.get(who_id, []) if row.kind == Kind.STAY]
        here = [row for row in slept if row.period.upper is None or row.period.upper > now]
        since = here[-1].period.lower if here else None
        for before in reversed(slept):  # Moving to another bed is the same stay.
            if since and before.period.upper == since:
                since = before.period.lower
        result.append(
            Found(
                who_id=who_id,
                is_household=who_id in families,
                bed=here[0].bed.label if here else None,
                since=since,
                last_night=max(
                    (row.period.upper for row in slept if row.period.upper), default=None
                ),
            )
        )
    return result


def sleeps_somewhere(ids: Collection[UUID]) -> bool:
    """In a bed, or with a bed that waits for them. At any shelter."""
    return Allocation.objects.filter(_is(ids), active(clock.now())).exists()


def asked_since(moment: datetime) -> set[UUID]:
    """Who waits for a bed and asked for it since this moment. Without a time, we keep them."""
    rows = WaitlistEntry.objects.filter(closed_at=None)
    return {row.who_id for row in rows if row.since is None or row.since >= moment}


def last_nights() -> dict[UUID, datetime | None]:
    """When each guest left for the last time. Empty for someone who has a bed now."""
    last: dict[UUID, datetime | None] = {}
    rows = Allocation.objects.filter(kind=Kind.STAY, cancelled_at=None)
    for guest_id, household_id, period in rows.values_list("guest_id", "household_id", "period"):
        who = guest_id or household_id
        assert who  # noqa: S101 The database guarantees one of the two.
        before = last.get(who, period.upper)
        last[who] = None if before is None or period.upper is None else max(before, period.upper)
    return last


def stays_of(ids: Collection[UUID], sites: Iterable[SiteName]) -> list[dict[str, Any]]:
    """The stays at these shelters, oldest first. A copy for the guest needs them."""
    names = {UUID(site.id): site.name for site in sites}
    rows = Allocation.objects.filter(
        _is(ids), kind=Kind.STAY, cancelled_at=None, bed__room__site_id__in=names
    ).select_related("bed__room")
    return [
        {
            "site": names[row.bed.room.site_id],
            "bed": row.bed.label,
            "since": row.period.lower,
            "until": row.period.upper,
            "going_to": row.going_to,
        }
        for row in rows.order_by("period", "pk")
    ]


def forget(ids: Collection[UUID], sites: Collection[SiteName]) -> None:
    """Delete stays and waiting list entries. The numbers of past nights stay, without names.

    `sites` are all shelters of the organisation.
    """
    touched = {
        *Allocation.objects.filter(_is(ids)).values_list("bed__room__site_id", flat=True),
        *WaitlistEntry.objects.filter(_is(ids)).values_list("site_id", flat=True),
    }
    keep_numbers([site for site in sites if UUID(site.id) in touched], NIGHTS_IN_REPORTS)
    for model in (Checklist, WaitlistEntry, Allocation):
        model._default_manager.filter(_is(ids)).delete()
    for site_id in touched:
        live.announce(BEDS_CHANGED, site_id)
