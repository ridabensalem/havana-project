"""Counting past nights. Only the system may call this, and it returns numbers without names."""

from collections import Counter
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from django.db.backends.postgresql.psycopg_any import DateTimeTZRange
from django.db.models import Exists, OuterRef, Q

from modules.access.api import SiteName
from modules.beds.models import Allocation, Kind, NightCount, Source, WaitlistEntry
from modules.core import clock
from modules.guests import api as guests

# Whoever is in a bed at this hour slept here. A new day of the reports begins then too.
COUNTED_AT = time(3)


@dataclass(frozen=True)
class Night:
    beds: int
    people: int
    waits: tuple[int, ...]


def _moment(site: SiteName, night: date) -> datetime:
    """When the night of this day is counted: early the next morning."""
    return datetime.combine(night + timedelta(days=1), COUNTED_AT, ZoneInfo(site.timezone))


def last_night(site: SiteName) -> date:
    """The newest night that is over."""
    today = clock.now().astimezone(ZoneInfo(site.timezone)).date()
    newest = today - timedelta(days=1)
    return newest if clock.now() >= _moment(site, newest) else newest - timedelta(days=1)


def _waits(site: SiteName, start: datetime, end: datetime) -> list[tuple[datetime, int]]:
    """Only guests who got a bed. An entry can also close for another reason.

    A request from outreach waits at every shelter, and counts where the guest got the bed.
    """
    got_bed = Allocation.objects.filter(
        Q(guest=OuterRef("guest")) | Q(household=OuterRef("household")),
        kind=Kind.STAY,
        period__startswith=OuterRef("closed_at"),
    )
    here = got_bed.filter(bed__room__site_id=site.id)
    rows = WaitlistEntry.objects.filter(
        Q(Exists(here)) | (Q(Exists(got_bed)) & ~Q(source=Source.OUTREACH)),
        site_id=site.id,
        since__isnull=False,
        closed_at__gte=start,
        closed_at__lt=end,
    )
    return [
        (closed, max(0, round((closed - since).total_seconds() / 60)))
        for since, closed in rows.values_list("since", "closed_at")
        if since and closed
    ]


def nights(site: SiteName, first: date, last: date) -> dict[date, Night]:
    """Every night from the first to the last one."""
    days = [first + timedelta(days=number) for number in range((last - first).days + 1)]
    saved = {
        row.night: Night(row.beds, row.people, tuple(row.waits))
        for row in NightCount.objects.filter(site_id=site.id, night__in=days)
    }
    start, end = _moment(site, first - timedelta(days=1)), _moment(site, last)
    stays = list(
        Allocation.objects.filter(
            bed__room__site_id=site.id,
            kind=Kind.STAY,
            cancelled_at=None,
            period__overlap=DateTimeTZRange(start, end, "[]"),
        ).values_list("bed_id", "household_id", "period")
    )
    sizes = guests.households({family for _, family, _ in stays if family})
    waits = _waits(site, start, end)
    found = {}
    for day in days:
        moment = _moment(site, day)
        here = {
            bed: family
            for bed, family, period in stays
            if period.lower <= moment and (period.upper is None or period.upper > moment)
        }
        families: Counter[UUID] = Counter(family for family in here.values() if family)
        # A small child may sleep with a parent. So a family counts as its people.
        people = len(here) + sum(
            max(0, sizes[family].adults + sizes[family].children - beds)
            for family, beds in families.items()
        )
        before = _moment(site, day - timedelta(days=1))
        minutes = tuple(wait for closed, wait in waits if before <= closed < moment)
        found[day] = saved.get(day) or Night(len(here), people, minutes)
    return found


def keep_numbers(sites: Collection[SiteName], days: int) -> None:
    """Write down the past nights of these shelters. What is written already stays."""
    for site in sites:
        last = last_night(site)
        counted = nights(site, last - timedelta(days=days - 1), last)
        NightCount.objects.bulk_create(
            [
                NightCount(
                    site_id=site.id,
                    night=day,
                    beds=night.beds,
                    people=night.people,
                    waits=list(night.waits),
                )
                for day, night in counted.items()
            ],
            ignore_conflicts=True,
        )
