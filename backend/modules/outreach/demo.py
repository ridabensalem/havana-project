"""The cold night in design/demo-data.json."""

from datetime import datetime, timedelta
from typing import Any

from django.utils.text import slugify

from modules.core import clock
from modules.core.demo import demo_id
from modules.outreach.models import (
    ActionKind,
    Alert,
    AlertKind,
    ColdPlan,
    Contact,
    Forecast,
    Gift,
    NightResult,
    SyncAction,
    Team,
    TeamMember,
    Trip,
)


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
    # Everyone on duty was told, so the job does not tell them again.
    plan = ColdPlan.objects.get(organisation_id=organisation)
    for person in data["staff"]:
        if person["role"] != "case_worker":
            Alert.objects.create(
                plan=plan,
                staff_id=demo_id("staff", person["persona"]),
                kind=AlertKind.OPEN,
                channel="sms" if person["role"] == "outreach_worker" else "email",
                at=plan.opened_at,
            )
    readings = [
        [(first_hour + timedelta(hours=number)).isoformat(), temperature]
        for number, temperature in enumerate(forecast)
    ]
    Forecast.objects.create(
        organisation_id=organisation, fetched_at=clock.DEMO_EVENING, readings=readings
    )
    _seed_contacts(data, organisation)
    _seed_team_north(night, organisation)


# The design says only that seven of nine have a bed. These sleep at Harbour Street.
MET_BY_TEAM_NORTH = (
    ("Kofi", "Mill bridge", "16:20"),
    ("Nino", "Mill bridge", "16:25"),
    ("Dede", "River path", "16:50"),
    ("Yusuf", "River path", "16:55"),
    ("Marta", "Market hall", "17:10"),
    ("Lena", "Market hall", "17:15"),
)


def _seed_team_north(night: dict[str, Any], organisation: Any) -> None:
    team = Team.objects.get(organisation_id=organisation, name="Team North")
    station = Team.objects.get(organisation_id=organisation, name="Team Station")
    manager = demo_id("staff", "helena")

    def meet(name: str, place: str, at: datetime, **more: Any) -> None:
        Contact.objects.create(
            id=demo_id("contact", name),
            organisation_id=organisation,
            team=team,
            made_by=manager,
            changed_by=manager,
            name=name,
            place=place,
            wants_bed=True,
            met_at=at,
            changed_at=at,
            asked_at=at,
            version=demo_id("sync_action", name),
            **more,
        )

    for name, place, time in MET_BY_TEAM_NORTH:
        meet(name, place, _today(time), guest_id=demo_id("guest", name))
    drives, waits = night["teams"][:2]
    arrives = _today(drives["arrives"])
    trip = Trip.objects.create(
        id=demo_id("trip", "Team North"),
        team=team,
        site_id=demo_id("site", "harbour-street"),
        arrives_at=arrives,
        planned_by_id=manager,
        planned_at=_today("18:10"),
    )
    ride = {"ride_with": team, "ride_at": arrives, "trip": trip}
    meet("Man, grey hat", "Market hall", _today("18:05"), **ride)
    Contact.objects.filter(id=demo_id("contact", "Emre")).update(trip=trip)
    Team.objects.filter(pk=team.pk).update(seen_at=clock.DEMO_EVENING, hands_out=[], back_at=None)
    Team.objects.filter(pk=station.pk).update(
        seen_at=_today(waits["offline_last_seen"]),
        hands_out=[Gift.BLANKET, Gift.HOT_DRINK],
        back_at=_today(waits["back"]),
    )


def clear(data: dict[str, Any]) -> None:
    """Runs before the guests are replaced, because contacts point at them."""
    organisation = demo_id("organisation", slugify(data["organisation"]))
    Contact.objects.filter(organisation_id=organisation).delete()
    Trip.objects.filter(team__organisation_id=organisation).delete()
    for model in (Forecast, NightResult):
        model._default_manager.filter(organisation_id=organisation).delete()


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
