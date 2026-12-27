"""Reports count. They never name anyone, and they hide a number that could point at someone."""

from datetime import date, timedelta
from statistics import mean, median
from typing import Any
from zoneinfo import ZoneInfo

from modules.access.api import Actor, Role, SiteName
from modules.beds import api as beds
from modules.cases import api as cases
from modules.core import clock, rls
from modules.kitchen import api as kitchen

READERS = (Role.SHELTER_MANAGER, Role.ORGANISATION_ADMIN, Role.AUDITOR)
PERIODS = (7, 30, 90)
WEEK = 7
YEAR = timedelta(days=365)
# Fewer guests than this are hidden. See docs/decisions/0012-reports-and-records.md.
ENOUGH_GUESTS = 5


def _few(number: int) -> bool:
    """Nobody at all points at nobody."""
    return 0 < number < ENOUGH_GUESTS


def _groups(first: date, last: date) -> list[tuple[date, date]]:
    """Single nights in one week. Otherwise weeks, counted back from the last night."""
    if (last - first).days < WEEK:
        return [(day, day) for day in _days(first, last)]
    groups, end = [], last
    while end >= first:
        groups.append((max(first, end - timedelta(days=WEEK - 1)), end))
        end -= timedelta(days=WEEK)
    return groups[::-1]


def _days(first: date, last: date) -> list[date]:
    return [first + timedelta(days=number) for number in range((last - first).days + 1)]


def _wait(minutes: list[int]) -> dict[str, Any]:
    if _few(len(minutes)):
        return {"few_guests": True, "guests": None, "minutes": None}
    usual = round(median(minutes)) if minutes else None
    return {"few_guests": False, "guests": len(minutes), "minutes": usual}


def _homes(site: SiteName, today: date) -> dict[str, Any]:
    """Guests who moved into a home in the last 12 months."""
    found = cases.housed(site.id, today - YEAR, today)
    moved_in, still = len(found), sum(item.still_home for item in found)
    if _few(moved_in):
        return {"few_guests": True, "moved_in": None, "still_home": None, "days": None}
    return {
        "few_guests": False,
        "moved_in": moved_in,
        # Both numbers together would show how many are not there.
        "still_home": None if _few(still) or _few(moved_in - still) else still,
        "days": round(median(item.days for item in found)) if found else None,
    }


def _shelter(site: SiteName, all_beds: int, period: int) -> dict[str, Any]:
    last = beds.last_night(site)
    first = last - timedelta(days=period - 1)
    nights = beds.nights(site, first, last)
    spare = kitchen.spare_portions(site.id, first, last)
    dinners = {day: night.people + spare.get(day, 0) for day, night in nights.items()}
    columns = []
    for start, end in _groups(first, last):
        days = _days(start, end)
        # One small night hides its whole week, or two reports together would show it.
        hidden = any(_few(nights[day].people) or _few(nights[day].beds) for day in days)
        columns.append(
            {
                "first": start,
                "last": end,
                "beds": None if hidden else round(mean(nights[day].beds for day in days)),
                "dinners": None if hidden else round(mean(dinners[day] for day in days)),
            }
        )
    # With one hidden number, a total would give it away.
    complete = all(column["beds"] is not None for column in columns)
    taken = mean(night.beds for night in nights.values())
    return {
        "slug": site.slug,
        "name": site.name,
        "protected": site.protected,
        "beds": all_beds,
        "first": first,
        "last": last,
        "no_numbers": all(column["beds"] is None for column in columns),
        "percent": round(100 * taken / all_beds) if complete and all_beds else None,
        "dinners": sum(dinners.values()) if complete else None,
        "columns": columns,
        "homes": _homes(site, clock.now().astimezone(ZoneInfo(site.timezone)).date()),
        "wait": _wait([wait for night in nights.values() for wait in night.waits]),
    }


def report(actor: Actor, period: int) -> dict[str, Any]:
    """A manager gets their own shelters. The system counts, because nobody here sees guests."""
    sites = {site.id: site for held in actor.held if held.role in READERS for site in held.sites}
    with rls.system():
        numbers = beds.count_beds(sites)
        shown = [_shelter(site, numbers.get(site.id, 0), period) for site in sites.values()]
    return {"now": clock.now(), "nights": period, "shelters": shown}
