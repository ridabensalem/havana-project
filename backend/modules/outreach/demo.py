"""The cold night in design/demo-data.json."""

from datetime import datetime, timedelta
from typing import Any

from django.utils.text import slugify

from modules.core import clock
from modules.core.demo import demo_id
from modules.outreach.models import ActionKind, ColdPlan, Contact, SyncAction, Team, TeamMember


def seed(data: dict[str, Any]) -> None:
    night = data["cold_night"]
    organisation = demo_id("organisation", slugify(data["organisation"]))
    forecast = night["forecast_from_18_00_hourly"]
    lowest = min(forecast)
    first_hour = clock.DEMO_EVENING.replace(hour=18, minute=0)
    ColdPlan.objects.filter(organisation_id=organisation).delete()
    ColdPlan.objects.create(
        id=demo_id("cold_plan", "tonight"),
        organisation_id=organisation,
        opened_at=datetime.fromisoformat(night["opened_at"]),
        lowest_temperature=lowest,
        lowest_at=first_hour + timedelta(hours=forecast.index(lowest)),
    )
    _seed_contacts(data, organisation)


def clear(data: dict[str, Any]) -> None:
    """Runs before the guests are replaced, because contacts point at them."""
    organisation = demo_id("organisation", slugify(data["organisation"]))
    Contact.objects.filter(organisation_id=organisation).delete()


def _seed_contacts(data: dict[str, Any], organisation: Any) -> None:
    """Teams, and the two people whom the shelter knows already.

    The two that wait on the phone are not here. The outreach app puts them on the phone.
    """
    teams = {}
    for name in ("Team North", "Team Station"):
        teams[name], _ = Team.objects.update_or_create(
            organisation_id=organisation,
            name=name,
            defaults={},
            create_defaults={"id": demo_id("team", name)},
        )
    tonight = data["outreach_tonight"]
    for person in data["staff"]:
        if "team" in person:
            TeamMember.objects.update_or_create(
                staff_id=demo_id("staff", person["persona"]),
                defaults={"team": teams[person["team"]]},
            )
    worker = demo_id("staff", "samir")
    for entry in tonight["contacts"]:
        if entry["sync"] != "sent":
            continue
        ride, at = entry.get("ride"), _today(entry["at"])
        first = demo_id("sync_action", entry["name"])
        words = {"name": entry["name"], "place": entry["place"], "wants_bed": entry["wants_bed"]}
        contact = Contact.objects.create(
            id=demo_id("contact", entry["name"]),
            organisation_id=organisation,
            team=teams[tonight["team"]],
            made_by=worker,
            changed_by=worker,
            met_at=at,
            changed_at=at,
            asked_at=at,
            version=first,
            guest_id=demo_id("guest", entry["name"]),
            ride_with=ride and teams[ride["team"]],
            ride_at=ride and _today(ride["at"]),
            **words,
        )
        SyncAction.objects.create(
            id=first,
            contact=contact,
            staff_id=worker,
            kind=ActionKind.CONTACT,
            number=0,
            at=at,
            received_at=at,
            result="applied",
            **words,
        )


def _today(time: str) -> datetime:
    hour, minute = time.split(":")
    return clock.DEMO_EVENING.replace(hour=int(hour), minute=int(minute))
