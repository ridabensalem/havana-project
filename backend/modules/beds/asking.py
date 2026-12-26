"""Bed requests from outreach. Only for the system, after the caller checked who is asking.

An outreach worker sees no beds and no waiting list, only the answer for someone they met.
"""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from modules.beds.models import Allocation, Kind, Source, WaitlistEntry
from modules.beds.services import BEDS_CHANGED
from modules.core import clock, live


@dataclass(frozen=True)
class BedNews:
    """What a guest's newest hold or stay means now."""

    allocation_id: UUID
    is_theirs: bool
    site_id: UUID
    label: str
    # When a hold ends or ended. Empty for a stay, and when someone ended it by hand.
    until: datetime | None


def ask_for_bed(guest_id: UUID, site_ids: Collection[str]) -> None:
    """Put the guest on the waiting list of these shelters. Which rooms suit is not asked yet."""
    waits = set(
        WaitlistEntry.objects.filter(guest_id=guest_id, closed_at=None).values_list(
            "site_id", flat=True
        )
    )
    for site_id in site_ids:
        if UUID(site_id) not in waits:
            WaitlistEntry.objects.create(
                site_id=site_id,
                guest_id=guest_id,
                fits=[],
                source=Source.OUTREACH,
                since=clock.now(),
            )
        live.announce(BEDS_CHANGED, site_id)


def _close(guest_id: UUID, **where: UUID) -> None:
    entries = WaitlistEntry.objects.filter(
        guest_id=guest_id, source=Source.OUTREACH, closed_at=None, **where
    )
    for site_id in list(entries.values_list("site_id", flat=True)):
        live.announce(BEDS_CHANGED, site_id)
    entries.update(closed_at=clock.now())


def who_waits(guest_ids: Collection[UUID]) -> set[tuple[UUID | None, UUID]]:
    """Guest and shelter of every open request from outreach."""
    entries = WaitlistEntry.objects.filter(
        guest_id__in=guest_ids, source=Source.OUTREACH, closed_at=None
    )
    return set(entries.values_list("guest_id", "site_id"))


def stop_asking(guest_id: UUID) -> None:
    _close(guest_id)


def refuse(guest_id: UUID, site_id: UUID) -> None:
    """This shelter has no bed. The others go on looking."""
    _close(guest_id, site_id=site_id)


def _newest(guest_ids: Collection[UUID]) -> dict[UUID, Allocation]:
    rows = Allocation.objects.filter(guest_id__in=guest_ids).select_related("bed__room")
    # One that is still theirs comes last, also when two began at the same moment.
    return {
        row.who_id: row
        for row in sorted(
            rows, key=lambda row: (row.period.lower, row.cancelled_at is None, str(row.pk))
        )
    }


def last_bed(guest_id: UUID) -> UUID | None:
    found = _newest([guest_id]).get(guest_id)
    return found.pk if found else None


def news_about(guest_ids: Collection[UUID]) -> dict[UUID, BedNews]:
    now = clock.now()
    return {
        guest_id: BedNews(
            allocation_id=row.pk,
            is_theirs=row.cancelled_at is None
            and (row.period.upper is None or row.period.upper > now),
            site_id=row.bed.room.site_id,
            label=row.bed.label,
            until=row.period.upper if row.kind == Kind.HOLD and row.cancelled_at is None else None,
        )
        for guest_id, row in _newest(guest_ids).items()
    }
