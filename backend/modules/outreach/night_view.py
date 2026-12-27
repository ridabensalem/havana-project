"""Everything that a manager sees on a cold night."""

from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Any

from modules.access.api import Actor, Role, SiteName, organisations, staff_names
from modules.beds import api as beds
from modules.core import clock, rls
from modules.outreach.cold_night import Rule, night_start, stored, tonights, zone_of
from modules.outreach.models import ColdPlan, Contact, Team
from modules.outreach.promise import count, is_on_the_way, result_of, who_asked
from modules.volunteers import api as volunteers

# A phone looks again every minute while it has a connection.
OFFLINE_AFTER = timedelta(minutes=10)


def organisation_of_manager(actor: Actor) -> str:
    return next(held.organisation_id for held in actor.held if held.role == Role.SHELTER_MANAGER)


def _plan(organisation_id: str, start: datetime) -> dict[str, Any] | None:
    """The plan that is open, or the last one that closed this night."""
    found = ColdPlan.objects.filter(organisation_id=organisation_id)
    plan = (
        found.filter(closed_at=None).first()
        or found.filter(closed_at__gte=start).order_by("-closed_at").first()
    )
    if plan is None:
        return None
    names = staff_names({key for key in (plan.opened_by_id, plan.closed_by_id) if key})
    return {
        "id": plan.pk,
        "is_open": plan.closed_at is None,
        "opened_at": plan.opened_at,
        "opened_by": names.get(plan.opened_by_id) if plan.opened_by_id else None,
        "open_reason": plan.open_reason,
        "closed_at": plan.closed_at,
        "closed_by": names.get(plan.closed_by_id) if plan.closed_by_id else None,
        "close_reason": plan.close_reason,
    }


def _teams(
    organisation_id: str, contacts: Sequence[Contact], sites: Sequence[SiteName], now: datetime
) -> list[dict[str, Any]]:
    names = {site.id: site.name for site in sites if not site.protected}

    def ride(team: Team) -> dict[str, Any] | None:
        riders = [
            row for row in contacts if row.ride_with_id == team.pk and is_on_the_way(row, now)
        ]
        if not riders:
            return None
        trip = riders[0].trip
        return {
            "first": riders[0].name,
            "more": len(riders) - 1,
            "site": names.get(str(trip.site_id)) if trip else None,
            "arrives_at": riders[0].ride_at,
        }

    return [
        {
            "id": team.pk,
            "name": team.name,
            "ride": ride(team),
            "hands_out": team.hands_out,
            "back_at": team.back_at if team.back_at and team.back_at > now else None,
            "seen_at": team.seen_at,
            "offline": team.seen_at is None or now - team.seen_at > OFFLINE_AFTER,
        }
        for team in Team.objects.filter(organisation_id=organisation_id).order_by("name")
    ]


def tonight(actor: Actor) -> dict[str, Any]:
    organisation_id, now = organisation_of_manager(actor), clock.now()
    mine = set(actor.site_ids(Role.SHELTER_MANAGER))
    with rls.system():
        sites = organisations()[organisation_id]
        found = beds.beds_tonight([site.id for site in sites])
    zone = zone_of(sites)
    start = night_start(now, zone)
    plan = _plan(organisation_id, start)
    contacts = who_asked(organisation_id, start)
    numbers = count(contacts, now, is_over=plan is not None and not plan["is_open"])
    result = result_of(organisation_id, start)
    rule = Rule()

    def shelter(site: SiteName) -> dict[str, Any]:
        extra = found[site.id].extra
        return {
            "slug": site.slug,
            "name": site.name,
            "protected": site.protected,
            "free": found[site.id].free,
            "extra": extra
            and {
                "place": extra.place,
                "at_most": extra.at_most,
                "ready": extra.ready if plan else 0,
                "taken": extra.taken,
            },
            "mine": site.id in mine,
            # Only its own manager can do something about it.
            "show_extra_beds": bool(
                site.id in mine
                and plan
                and plan["is_open"]
                and extra
                and extra.ready
                and not extra.on_board
                and found[site.id].needs_extra
            ),
        }

    return {
        "now": now,
        "timezone": zone,
        "plan": plan,
        "opens_at": rule.opens_at,
        "closes_above": rule.closes_above,
        "readings": [
            {"at": item.at, "temperature": item.temperature}
            for item in tonights(stored(organisation_id), start)
        ],
        "promise": {
            # The morning count is the last word.
            "asked": (result or numbers).asked,
            "have_bed": (result or numbers).have_bed,
            "on_the_way": (result or numbers).on_the_way,
            "turned_away": (result or numbers).turned_away,
            "waiting": 0 if result else numbers.waiting,
            "gone": [vars(person) for person in numbers.gone],
        },
        "shelters": [shelter(site) for site in sites],
        "teams": _teams(organisation_id, contacts, sites, now),
        "night_team": volunteers.night_team(mine, start),
    }
