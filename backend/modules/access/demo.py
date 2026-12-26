"""The invented organisation, sites and staff in design/demo-data.json."""

from datetime import UTC, datetime, time
from typing import Any

from allauth.mfa.models import Authenticator
from django.contrib.auth.hashers import make_password
from django.utils.text import slugify

from modules.access.models import AuditEvent, Organisation, RoleAssignment, Site, StaffUser
from modules.core import clock
from modules.core import demo as core_demo
from modules.core.demo import demo_id
from modules.core.errors import ApiError


def seed(data: dict[str, Any]) -> None:
    slug = slugify(data["organisation"])
    organisation, _ = Organisation.objects.update_or_create(
        id=demo_id("organisation", slug), defaults={"slug": slug, "name": data["organisation"]}
    )
    for site in data["sites"]:
        Site.objects.update_or_create(
            id=demo_id("site", site["slug"]),
            defaults={
                "organisation": organisation,
                "slug": site["slug"],
                "name": site["name"],
                "protected": site["protected"],
                "timezone": data["timezone"],
                "minutes_by_van": site.get("minutes_away_by_van"),
            },
        )
    people = [demo_id("staff", person["persona"]) for person in data["staff"]]
    RoleAssignment.objects.filter(staff_id__in=people).delete()
    Authenticator.objects.filter(user_id__in=people).delete()
    for person in data["staff"]:
        account = {
            "email": f"{person['persona']}@demo.invalid",
            "name": person["name"],
            "is_active": True,
        }
        # No password works. A new one at each reset would sign everybody out.
        user, _ = StaffUser.objects.update_or_create(
            id=demo_id("staff", person["persona"]),
            defaults=account,
            create_defaults={**account, "password": make_password(None)},
        )
        RoleAssignment.objects.create(
            id=demo_id("role", person["persona"]),
            staff=user,
            role=person["role"],
            organisation=organisation,
            site_id=demo_id("site", person["site"]) if "site" in person else None,
            starts_at=clock.DEMO_EVENING.replace(month=1, day=1, hour=0, minute=0),
        )


def seed_opened(data: dict[str, Any]) -> None:
    """Audit events stay after a reset, so each one is added once."""
    actions = {"case worker": "case_opened", "bed details only": "guest_viewed"}
    rosa = data["case_rosa"]
    people = {person["name"]: person["persona"] for person in data["staff"]}
    AuditEvent.objects.bulk_create(
        [
            AuditEvent(
                id=demo_id("opened", entry["who"]),
                at=datetime.combine(
                    clock.DEMO_EVENING.date(), time.fromisoformat(entry["at"]), UTC
                ),
                action=actions[entry["as"]],
                organisation_id=demo_id("organisation", slugify(data["organisation"])),
                site_id=demo_id("site", "harbour-street"),
                staff_id=demo_id("staff", people[entry["who"]]),
                guest_id=demo_id("guest", rosa["guest"]),
            )
            for entry in rosa["opened_by"]
        ],
        ignore_conflicts=True,
    )


def find_persona(persona: str) -> tuple[StaffUser, str]:
    for person in core_demo.data()["staff"]:
        if person["persona"] == persona and "lands_on" in person:
            user = StaffUser.objects.filter(id=demo_id("staff", persona)).first()
            if user:
                return user, person["lands_on"]
    raise ApiError("unknown_persona", "There is no such person in the demo.")
