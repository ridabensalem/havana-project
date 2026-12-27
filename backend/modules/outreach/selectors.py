from collections.abc import Collection
from datetime import timedelta
from typing import Any
from uuid import UUID

from django.conf import settings

from modules.access.api import Actor, Role, staff_names
from modules.beds import api as beds
from modules.core import clock, rls
from modules.core.demo import demo_id
from modules.outreach.models import BedAsk, ColdPlan, Contact, Team, TeamMember

SHOWN_FOR = timedelta(hours=24)


def current_plan() -> ColdPlan | None:
    """Row-level security keeps this inside the person's own organisation."""
    return ColdPlan.objects.filter(closed_at=None).order_by("-opened_at").first()


def cold_plan_is_open(organisation_id: str) -> bool:
    """For every role. It says nothing about guests, teams or places."""
    with rls.system():
        return ColdPlan.objects.filter(organisation_id=organisation_id, closed_at=None).exists()


def my_team() -> Team | None:
    """Row-level security shows a person only their own membership."""
    mine = TeamMember.objects.select_related("team").first()
    return mine.team if mine else None


def _teams_of(staff_ids: Collection[UUID]) -> dict[UUID, str]:
    with rls.system():
        return dict(
            Team.objects.filter(members__in=staff_ids).values_list("members__staff_id", "name")
        )


def version_shown(contact: Contact) -> dict[str, Any]:
    """The record on the server, for the person who has to choose."""
    return {
        "version": contact.version,
        "name": contact.name,
        "place": contact.place,
        "gave": contact.gave,
        "wants_bed": contact.wants_bed,
        "changed_at": contact.changed_at,
        "changed_by": staff_names([contact.changed_by])[contact.changed_by],
        "changed_by_team": _teams_of([contact.changed_by]).get(contact.changed_by),
    }


def tonight(actor: Actor) -> dict[str, Any]:
    """What a phone may keep: the plan, and the people whom this team met in the last day."""
    now, team = clock.now(), my_team()
    # Row-level security leaves only this team, its rides and what this person wrote.
    contacts = list(
        Contact.objects.filter(changed_at__gt=now - SHOWN_FOR)
        .select_related("ride_with")
        .order_by("-met_at", "pk")
    )
    sites = {
        UUID(site.id): site
        for held in actor.held
        if held.role == Role.OUTREACH_WORKER
        for site in held.sites
    }
    asking = {row.guest_id for row in contacts if row.wants_bed and row.guest_id}
    with rls.system():
        news = beds.news_about(asking)
        open_asks, all_asks = set(), set()
        for contact_id, declined in BedAsk.objects.filter(contact__in=contacts).values_list(
            "contact_id", "declined_at"
        ):
            all_asks.add(contact_id)
            if declined is None:
                open_asks.add(contact_id)

    def bed(contact: Contact) -> dict[str, Any]:
        answer: dict[str, Any] = {
            "status": "not_wanted",
            "site": None,
            "label": None,
            "until": None,
            "asked_at": contact.asked_at,
        }
        if not contact.wants_bed:
            return answer
        found = news.get(contact.guest_id) if contact.guest_id else None
        site = sites.get(found.site_id) if found else None
        # A bed at a protected shelter is not told, and no other shelter looks any more.
        secret = found and found.is_theirs and (site is None or site.protected)
        if secret:
            return {**answer, "status": "closed"}
        if found and site and found.is_theirs:
            here = {"site": site.name, "label": found.label, "until": found.until}
            return {**answer, **here, "status": "confirmed"}
        if contact.pk in all_asks and contact.pk not in open_asks:
            return {**answer, "status": "declined"}
        if found and site and not site.protected and found.allocation_id != contact.bed_before:
            return {**answer, "status": "lapsed", "until": found.until}
        return {**answer, "status": "sent"}

    return {
        "staff": actor.staff_id,
        "demo_worker": settings.DEMO_MODE and actor.staff_id == str(demo_id("staff", "samir")),
        "now": now,
        "timezone": next((site.timezone for site in sites.values()), "UTC"),
        "team": team.name if team else None,
        "plan": current_plan(),
        "contacts": [
            {
                "id": contact.pk,
                "version": contact.version,
                "name": contact.name,
                "place": contact.place,
                "gave": contact.gave,
                "wants_bed": contact.wants_bed,
                "met_at": contact.met_at,
                "changed_at": contact.changed_at,
                "bed": bed(contact),
                "ride": contact.ride_with
                and {"team": contact.ride_with.name, "at": contact.ride_at},
            }
            for contact in contacts
        ],
    }


def requests(actor: Actor) -> list[dict[str, Any]]:
    """Teams that wait for an answer from the shelters where this person works."""
    sites = {
        UUID(site.id): site
        for held in actor.held
        if held.role in beds.BED_ROLES
        for site in held.sites
    }
    now = clock.now()
    asks = list(
        BedAsk.objects.filter(
            site_id__in=sites, declined_at=None, asked_at__gt=now - SHOWN_FOR
        ).order_by("asked_at", "pk")
    )
    with rls.system():  # The bed may be at another shelter.
        have_bed = beds.who_has_a_bed([ask.guest_id for ask in asks], now)
        waits = beds.who_waits([ask.guest_id for ask in asks])
    return [
        {
            "id": ask.pk,
            "team": ask.team_name,
            "name": ask.name,
            "place": ask.place,
            "met_at": ask.met_at,
            "timezone": sites[ask.site_id].timezone,
        }
        for ask in asks
        if ask.guest_id not in have_bed and (ask.guest_id, ask.site_id) in waits
    ]


def met(guest_ids: Collection[UUID]) -> list[Any]:
    """For the copy that a guest may ask for. Call it as the system."""
    return list(
        Contact.objects.filter(guest_id__in=guest_ids)
        .order_by("met_at", "pk")
        .values("name", "place", "gave", "met_at")
    )
