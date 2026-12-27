"""A team brings people to a shelter with enough free beds."""

from collections.abc import Collection
from datetime import datetime, time, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from django.http import Http404

from modules.access.api import Actor, SiteName, organisations, record
from modules.beds import api as beds
from modules.core import clock, live, rls
from modules.core.errors import ApiError
from modules.outreach.cold_night import CHANGED, night_start, zone_of
from modules.outreach.models import Contact, Team, Trip
from modules.outreach.promise import is_on_the_way, who_asked

# A ride belongs to this night.
AT_MOST_AHEAD = timedelta(hours=14)


def _team(organisation_id: str, team_id: UUID) -> Team:
    team = Team.objects.filter(pk=team_id, organisation_id=organisation_id).first()
    if team is None:
        raise Http404
    return team


def _open_sites(organisation_id: str) -> list[SiteName]:
    """Never one with a secret address. Its staff agree on a place to meet by phone."""
    with rls.system():
        return [site for site in organisations()[organisation_id] if not site.protected]


def _who_can_come(organisation_id: str, zone: str) -> list[tuple[Contact, beds.BedNews | None]]:
    """Everyone who asked tonight and does not sleep in a shelter already."""
    contacts = who_asked(organisation_id, night_start(clock.now(), zone))
    with rls.system():
        news = beds.news_about({row.guest_id for row in contacts if row.guest_id})
    found = []
    for contact in contacts:
        bed = news.get(contact.guest_id) if contact.guest_id else None
        bed = bed if bed and bed.is_theirs else None
        if bed is None or bed.until is not None:
            found.append((contact, bed))
    return found


def ride(organisation_id: str, team_id: UUID) -> dict[str, Any]:
    team, sites = _team(organisation_id, team_id), _open_sites(organisation_id)
    zone, now = zone_of(sites), clock.now()
    names = {UUID(site.id): site.name for site in sites}
    with rls.system():
        free = beds.beds_tonight([site.id for site in sites])
    people = _who_can_come(organisation_id, zone)
    trip = next(
        (
            row.trip
            for row, _ in people
            if row.trip and row.ride_with_id == team.pk and is_on_the_way(row, now)
        ),
        None,
    )
    return {
        "now": now,
        "timezone": zone,
        "team": {"id": team.pk, "name": team.name},
        "people": [
            {
                "id": row.pk,
                "name": row.name,
                "place": row.place,
                "asked_at": row.asked_at,
                "bed_held": bed is not None,
                # Empty for a protected shelter. The answer never says which one it is.
                "held_at": names.get(bed.site_id) if bed else None,
                "ride_with": row.ride_with.name
                if row.ride_with and is_on_the_way(row, now)
                else None,
                "ride_at": row.ride_at if is_on_the_way(row, now) else None,
                "comes_along": row.ride_with_id == team.pk and is_on_the_way(row, now),
            }
            for row, bed in people
        ],
        "shelters": [
            {"slug": site.slug, "name": site.name, "free": free[site.id].for_a_ride}
            for site in sites
        ],
        "to": trip and next((s.slug for s in sites if UUID(s.id) == trip.site_id), None),
        "arrives_at": trip and trip.arrives_at,
    }


def _moment(arrives: time, zone: str) -> datetime:
    here = clock.now().astimezone(ZoneInfo(zone))
    at = datetime.combine(here.date(), arrives, here.tzinfo)
    if at < here:
        at = datetime.combine(here.date() + timedelta(days=1), arrives, here.tzinfo)
    if at - here > AT_MOST_AHEAD:
        raise ApiError("too_late", "This moment has passed.", status=409)
    return at


def plan_ride(
    actor: Actor,
    organisation_id: str,
    team_id: UUID,
    *,
    contact_ids: Collection[UUID],
    slug: str,
    arrives: time,
) -> None:
    """Replaces the ride that this team has now. It does not hold a bed."""
    team, sites = _team(organisation_id, team_id), _open_sites(organisation_id)
    site = next((item for item in sites if item.slug == slug), None)
    if site is None:
        raise Http404
    list(Contact.objects.select_for_update().filter(pk__in=contact_ids).order_by("pk"))
    can_come = {row.pk: (row, bed) for row, bed in _who_can_come(organisation_id, zone_of(sites))}
    if not set(contact_ids) <= set(can_come):
        raise ApiError("changed_meanwhile", "This changed. Look again.", status=409)
    chosen = [can_come[key] for key in contact_ids]
    at = _moment(arrives, site.timezone)
    need = sum(bed is None or bed.site_id != UUID(site.id) for _, bed in chosen)
    with rls.system():
        free = beds.beds_tonight([site.id])[site.id].for_a_ride
        if need > free:
            raise ApiError(
                "not_enough_beds",
                "This shelter has too few free beds.",
                status=409,
                details={"free": free},
            )
        before = Contact.objects.filter(ride_with=team)
        dropped = [
            key
            for key in before.exclude(pk__in=contact_ids).values_list("guest_id", flat=True)
            if key
        ]
        before.update(ride_with=None, ride_at=None, trip=None)
        beds.expect(dropped, UUID(site.id), None)
        trip = Trip.objects.create(
            team=team,
            site_id=site.id,
            arrives_at=at,
            planned_by_id=actor.staff_id,
            planned_at=clock.now(),
        )
        Contact.objects.filter(pk__in=contact_ids).update(ride_with=team, ride_at=at, trip=trip)
        beds.expect([row.guest_id for row, _ in chosen if row.guest_id], UUID(site.id), at)
        for one in sites:
            live.announce(CHANGED, one.id)
    for row, _ in chosen:
        record(
            "ride_planned",
            organisation_id=organisation_id,
            site_id=site.id,
            staff_id=actor.staff_id,
            guest_id=row.guest_id,
        )
