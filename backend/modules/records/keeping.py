"""Old records are deleted by themselves, every night at three."""

from calendar import monthrange
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from modules.access.api import Actor, SiteName, admin_sites, organisation_of, organisations, record
from modules.beds import api as beds
from modules.cases import api as cases
from modules.core import clock, rls
from modules.core.idempotency import forget_about, forget_old
from modules.guests import api as guests
from modules.outreach import api as outreach
from modules.records.models import KeepingRules

RUNS_AT = time(3)


@dataclass(frozen=True)
class Due:
    guests: frozenset[UUID]
    cases: frozenset[UUID]


def months_before(moment: datetime, months: int) -> datetime:
    """Two months before 30 April is 28 or 29 February."""
    count = moment.year * 12 + moment.month - 1 - months
    year, month = count // 12, count % 12 + 1
    day = min(moment.day, monthrange(year, month)[1])
    return moment.replace(year=year, month=month, day=day)


def rules(organisation_id: str) -> KeepingRules:
    found = KeepingRules.objects.filter(organisation_id=organisation_id).first()
    return found or KeepingRules(organisation_id=organisation_id)


def due(organisation_id: str, now: datetime) -> Due:
    """What a clean-up at this moment deletes. Call it as the system."""
    keep = rules(organisation_id)
    long_ago = months_before(now, keep.guests)
    unused = months_before(now, keep.never_stayed)
    last = beds.last_nights()
    helped = cases.helped_since(organisation_id, long_ago)
    old = set()
    for who, family in guests.written_down_before(organisation_id, now).items():
        # A family can have one booking for everyone.
        nights = [last[item] for item in (who, family) if item in last]
        if nights:
            if any(night is None or night >= long_ago for night in nights) or who in helped:
                continue
            old.add(who)
    known = guests.written_down_before(organisation_id, unused)
    never = {who for who, family in known.items() if who not in last and family not in last}
    never -= cases.helped_since(organisation_id, unused)
    gone = (old - beds.asked_since(long_ago)) | (never - beds.asked_since(unused))
    closed = cases.closed_before(organisation_id, months_before(now, keep.cases))
    return Due(frozenset(gone), frozenset(closed) | frozenset(cases.cases_of(gone)))


def next_run(zone: str) -> datetime:
    here = clock.now().astimezone(ZoneInfo(zone))
    today = datetime.combine(here.date(), RUNS_AT, ZoneInfo(zone))
    return (
        today
        if today > here
        else datetime.combine(here.date() + timedelta(days=1), RUNS_AT, ZoneInfo(zone))
    )


def page(actor: Actor) -> dict[str, Any]:
    organisation_id, sites = organisation_of(actor), admin_sites(actor)
    zone = sites[0].timezone if sites else "UTC"
    run = next_run(zone)
    with rls.system():  # An admin gets two numbers, and never sees whose records they are.
        found = due(organisation_id, run)
    keep = rules(organisation_id)
    return {
        "guests": keep.guests,
        "cases": keep.cases,
        "never_stayed": keep.never_stayed,
        "now": clock.now(),
        "timezone": zone,
        "next_run": run,
        "next_guests": len(found.guests),
        "next_cases": len(found.cases),
    }


def save(actor: Actor, body: Mapping[str, int]) -> None:
    organisation_id = organisation_of(actor)
    names = ("guests", "cases", "never_stayed")
    keep = rules(organisation_id)
    before = "/".join(str(getattr(keep, name)) for name in names)
    after = "/".join(str(body[name]) for name in names)
    if before == after:
        return
    KeepingRules.objects.update_or_create(
        organisation_id=organisation_id, defaults={name: body[name] for name in names}
    )
    record(
        "keeping_changed",
        organisation_id=organisation_id,
        staff_id=actor.staff_id,
        reason=f"{before} → {after}",
    )


def delete(
    organisation_id: str,
    sites: tuple[SiteName, ...],
    who: frozenset[UUID],
    case_ids: frozenset[UUID],
) -> None:
    """In this order, because each one points at the next. Call it as the system."""
    all_cases = case_ids | cases.cases_of(who)
    forget_about([*who, *all_cases])
    cases.forget(all_cases)
    outreach.forget(who)
    beds.forget(who, sites)
    guests.forget(who)


def clean_up(organisation_id: str, sites: tuple[SiteName, ...]) -> None:
    """Safe to run twice. The second time finds nothing."""
    with rls.system():
        found = due(organisation_id, clock.now())
        about = {
            **dict.fromkeys(found.cases, "case_deleted"),
            **dict.fromkeys(found.guests, "guest_deleted"),
        }
        owners = cases.closed_before(organisation_id, clock.now())
        delete(organisation_id, sites, found.guests, found.cases)
        never = rules(organisation_id).never_stayed
        outreach.forget_before(organisation_id, months_before(clock.now(), never))
        for item, action in about.items():
            who = owners.get(item) if action == "case_deleted" else item
            if who is None:
                continue  # Its guest is deleted too, and has a line of their own.
            record(action, organisation_id=organisation_id, guest_id=who)


def clean_up_where_it_is_time() -> None:
    """Runs every hour, because organisations live in different time zones."""
    with rls.system():
        forget_old()
        everyone = organisations()
    for organisation_id, sites in everyone.items():
        zone = ZoneInfo(sites[0].timezone if sites else "UTC")
        if clock.now().astimezone(zone).hour == RUNS_AT.hour:
            clean_up(organisation_id, sites)
