"""The invented organisation, sites and staff in design/demo-data.json."""

from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

from allauth.mfa.models import Authenticator
from django.contrib.auth.hashers import make_password
from django.utils.text import slugify

from modules.access.models import Organisation, RoleAssignment, Site, StaffUser
from modules.core import clock
from modules.core import demo as core_demo
from modules.core.errors import ApiError


def demo_id(kind: str, name: str) -> UUID:
    """The same id after every reset, so that open pages keep working."""
    return uuid5(NAMESPACE_URL, f"https://demo.invalid/{kind}/{name}")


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


def find_persona(persona: str) -> tuple[StaffUser, str]:
    for person in core_demo.data()["staff"]:
        if person["persona"] == persona and "lands_on" in person:
            user = StaffUser.objects.filter(id=demo_id("staff", persona)).first()
            if user:
                return user, person["lands_on"]
    raise ApiError("unknown_persona", "There is no such person in the demo.")
