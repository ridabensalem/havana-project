"""Opens and closes the cold night plan, and tells everyone on duty once.

`decide` is a plain function. See docs/decisions/0016-cold-night-plan.md.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from functools import partial
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import connection, transaction

from modules.access.api import Actor, Role, SiteName, organisations, record, staff_on_duty
from modules.beds import api as beds
from modules.core import clock, live, messages, rls
from modules.core.errors import ApiError
from modules.outreach import weather
from modules.outreach.models import Alert, AlertKind, ColdPlan, Forecast
from modules.outreach.promise import close_night
from modules.outreach.weather import NoForecastError, Reading

OPEN, CLOSE = AlertKind.OPEN, AlertKind.CLOSE
ON_DUTY = (Role.INTAKE_WORKER, Role.SHELTER_MANAGER, Role.OUTREACH_WORKER, Role.KITCHEN_LEAD)
CHANGED = "cold_night_changed"
FIRST_HOUR, LAST_HOUR = 18, 9


@dataclass(frozen=True)
class Rule:
    opens_at: float = settings.COLD_PLAN_OPENS_AT
    closes_above: float = settings.COLD_PLAN_CLOSES_ABOVE
    at_least: timedelta = timedelta(hours=6)
    # How far ahead a cold hour opens the plan, and how long it must stay mild to close it.
    looks_ahead: timedelta = timedelta(hours=12)
    mild_for: timedelta = timedelta(hours=3)


@dataclass(frozen=True)
class Night:
    """An open plan."""

    opened_at: datetime
    # Someone opened it by hand. The forecast does not close it before this moment.
    open_until: datetime | None = None


def decide(
    forecast: Sequence[Reading],
    night: Night | None,
    now: datetime,
    rule: Rule,
    closed_until: datetime | None = None,
) -> str | None:
    """OPEN, CLOSE, or None if nothing changes. What a person decided wins for that night."""
    # The reading of 18:00 counts until 19:00.
    ahead = [
        item for item in forecast if now - timedelta(hours=1) < item.at <= now + rule.looks_ahead
    ]
    if not ahead:
        return None
    is_cold = min(item.temperature for item in ahead) <= rule.opens_at
    if night is None:
        return OPEN if is_cold and not (closed_until and now < closed_until) else None
    if night.open_until and now < night.open_until:
        return None
    soon = [item.temperature for item in ahead if item.at < now + rule.mild_for]
    mild = bool(soon) and min(soon) > rule.closes_above
    return CLOSE if mild and not is_cold and now - night.opened_at >= rule.at_least else None


def night_start(now: datetime, timezone: str) -> datetime:
    """A night begins at noon, so that an evening and its morning belong together."""
    here = now.astimezone(ZoneInfo(timezone))
    day = here.date() - timedelta(days=here.hour < 12)
    return datetime.combine(day, time(12), here.tzinfo)


def zone_of(sites: Sequence[SiteName]) -> str:
    return sites[0].timezone if sites else "UTC"


def _lock(organisation_id: str) -> None:
    """The job and a manager never change the same plan at the same moment."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 15))", [organisation_id])


def open_plan(organisation_id: str) -> ColdPlan | None:
    return ColdPlan.objects.filter(organisation_id=organisation_id, closed_at=None).first()


def tonights(readings: Sequence[Reading], start: datetime) -> list[Reading]:
    """From 18:00 to 09:00, as the chart shows it."""
    first = start.replace(hour=FIRST_HOUR)
    last = (start + timedelta(days=1)).replace(hour=LAST_HOUR)
    return [item for item in readings if first <= item.at <= last]


def look(organisation_id: str) -> None:
    """Every 30 minutes. Running it twice, or at the same time, changes nothing."""
    now = clock.now()
    with transaction.atomic(), rls.system():
        _lock(organisation_id)
        sites = organisations()[organisation_id]
        zone = zone_of(sites)
        start = night_start(now, zone)
        for one in (start - timedelta(days=1), start):
            close_night(organisation_id, [site.id for site in sites], one)
        try:
            readings = weather.service().readings(zone)
        except NoForecastError:
            return
        Forecast.objects.update_or_create(
            organisation_id=organisation_id,
            defaults={
                "fetched_at": now,
                "readings": [[item.at.isoformat(), item.temperature] for item in readings],
            },
        )
        plan = open_plan(organisation_id)
        by_hand = ColdPlan.objects.filter(
            organisation_id=organisation_id, closed_at__gte=start, closed_by__isnull=False
        )
        next_noon = start + timedelta(days=1)
        night = None
        if plan:
            end = night_start(plan.opened_at, zone) + timedelta(days=1)
            night = Night(plan.opened_at, end if plan.opened_by_id else None)
        verdict = decide(readings, night, now, Rule(), next_noon if by_hand.exists() else None)
        if verdict == OPEN:
            _open(organisation_id, sites, readings, start)
        elif verdict == CLOSE and plan:
            _close(plan, sites)
        elif plan:
            _keep_lowest(plan, readings, start)


def _lowest(readings: Sequence[Reading], start: datetime) -> dict[str, Any]:
    found = tonights(readings, start) or list(readings)
    if not found:
        return {"lowest_temperature": None, "lowest_at": None}
    lowest = min(found, key=lambda item: item.temperature)
    return {"lowest_temperature": round(lowest.temperature, 1), "lowest_at": lowest.at}


def _keep_lowest(plan: ColdPlan, readings: Sequence[Reading], start: datetime) -> None:
    ColdPlan.objects.filter(pk=plan.pk).update(**_lowest(readings, start))


def _open(
    organisation_id: str,
    sites: Sequence[SiteName],
    readings: Sequence[Reading],
    start: datetime,
    **by_hand: Any,
) -> None:
    plan = ColdPlan.objects.create(
        organisation_id=organisation_id,
        opened_at=clock.now(),
        **_lowest(readings, start),
        **by_hand,
    )
    _tell(plan, OPEN, sites)
    _record("cold_plan_opened", plan, plan.opened_by_id, plan.open_reason)


def _close(plan: ColdPlan, sites: Sequence[SiteName], **by_hand: Any) -> None:
    plan.closed_at = clock.now()
    for name, value in by_hand.items():
        setattr(plan, name, value)
    plan.save()
    for site in sites:
        beds.close_extra_beds(site)
    _tell(plan, CLOSE, sites)
    _record("cold_plan_closed", plan, plan.closed_by_id, plan.close_reason)


def _record(action: str, plan: ColdPlan, staff_id: UUID | None, reason: str) -> None:
    record(action, organisation_id=plan.organisation_id, staff_id=staff_id, reason=reason)


def _send(channel: str, staff_id: UUID, kind: str) -> None:
    messages.service().send(channel, staff_id, kind)


def _tell(plan: ColdPlan, kind: AlertKind, sites: Sequence[SiteName]) -> None:
    """One message for each person and change. The database refuses a second one."""
    now = clock.now()
    for staff_id, roles in staff_on_duty(str(plan.organisation_id), ON_DUTY).items():
        # A team outside has a phone in the hand, not a mailbox.
        channel = "sms" if Role.OUTREACH_WORKER in roles else "email"
        _, is_new = Alert.objects.get_or_create(
            plan=plan, staff_id=staff_id, kind=kind, defaults={"channel": channel, "at": now}
        )
        if is_new:
            transaction.on_commit(partial(_send, channel, staff_id, f"cold_plan_{kind.value}"))
    for site in sites:
        live.announce(CHANGED, site.id)


CHANGED_MEANWHILE = ApiError("changed_meanwhile", "This changed. Look again.", status=409)


def close_by_hand(actor: Actor, organisation_id: str, plan_id: UUID, reason: str) -> None:
    """The forecast cannot open it again this night. A person can."""
    with rls.system():
        _lock(organisation_id)
        plan = open_plan(organisation_id)
        if plan is None or plan.pk != plan_id:
            raise CHANGED_MEANWHILE
        sites = organisations()[organisation_id]
        _close(plan, sites, closed_by_id=actor.staff_id, close_reason=reason)


def open_by_hand(actor: Actor, organisation_id: str, reason: str) -> None:
    with rls.system():
        _lock(organisation_id)
        if open_plan(organisation_id):
            raise CHANGED_MEANWHILE
        sites = organisations()[organisation_id]
        zone = zone_of(sites)
        try:
            readings = stored(organisation_id) or weather.service().readings(zone)
        except NoForecastError:
            readings = []
        _open(
            organisation_id,
            sites,
            readings,
            night_start(clock.now(), zone),
            opened_by_id=actor.staff_id,
            open_reason=reason,
        )


def stored(organisation_id: str) -> list[Reading]:
    row = Forecast.objects.filter(organisation_id=organisation_id).first()
    return [Reading(datetime.fromisoformat(at), value) for at, value in row.readings] if row else []
