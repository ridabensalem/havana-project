"""The invented organisation, sites and staff in design/demo-data.json."""

from datetime import UTC, datetime, time, timedelta
from typing import Any

from allauth.mfa.models import Authenticator
from django.contrib.auth.hashers import make_password
from django.utils.text import slugify

from modules.access.models import (
    AuditEvent,
    Organisation,
    PhoneNotice,
    RoleAssignment,
    Site,
    StaffUser,
)
from modules.core import clock, rls
from modules.core import demo as core_demo
from modules.core.demo import demo_id
from modules.core.errors import ApiError

STARTED = datetime(2026, 9, 1, tzinfo=UTC)
ENDS = {"jonas": datetime(2027, 2, 1, tzinfo=UTC)}
# People whom the first design did not have.
MORE_STAFF: list[dict[str, Any]] = [
    {
        "persona": "vera",
        "name": "Vera L.",
        "role": "organisation_admin",
        "lands_on": "/staff/people",
    },
    {"persona": "ivo", "name": "Ivo N.", "role": "auditor", "lands_on": "/staff/audit"},
    {
        "persona": "paul",
        "name": "Paul T.",
        "role": "intake_worker",
        "site": "harbour-street",
        "ended": datetime(2026, 11, 30, 17, tzinfo=UTC),
    },
]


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
    _remove_what_visitors_added(organisation, data)
    for person in _staff(data):
        _account(person, organisation.pk)


def _staff(data: dict[str, Any]) -> list[dict[str, Any]]:
    return [*data["staff"], *MORE_STAFF]


def _remove_what_visitors_added(organisation: Organisation, data: dict[str, Any]) -> None:
    """Their accounts and shelters. Audit events point at both, so the rows themselves stay.

    Only the page for staff sets `made_with`. Accounts from the command create_staff stay.
    """
    PhoneNotice.objects.filter(site__organisation=organisation).delete()
    ours = [demo_id("staff", person["persona"]) for person in _staff(data)]
    here = RoleAssignment.objects.filter(organisation=organisation)
    visitors = StaffUser.objects.filter(pk__in=here.values("staff_id"), made_with__isnull=False)
    for user in visitors:
        here.filter(staff=user).delete()
        user.email, user.is_active = f"{user.pk}@demo.invalid", False
        user.name, user.made_with = "Someone from the demo", None
        user.set_unusable_password()
        user.save()
    here.filter(staff_id__in=ours).delete()
    sites = [demo_id("site", site["slug"]) for site in data["sites"]]
    Site.objects.filter(organisation=organisation, closed_at=None).exclude(pk__in=sites).update(
        closed_at=clock.now()
    )


def _account(person: dict[str, Any], organisation_id: Any) -> StaffUser:
    """The account, its role and no phone, as after a reset."""
    persona, staff_id = person["persona"], demo_id("staff", person["persona"])
    ended = person.get("ended")
    account = {
        "email": f"{persona}@demo.invalid",
        "name": person["name"],
        "is_active": not ended,
        "ended_at": ended,
        "first_password_until": None,
    }
    # No password works. A new one at each reset would sign everybody out.
    user, _ = StaffUser.objects.update_or_create(
        id=staff_id,
        defaults=account,
        create_defaults={**account, "password": make_password(None)},
    )
    Authenticator.objects.filter(user=user).delete()
    RoleAssignment.objects.filter(staff=user, organisation_id=organisation_id).delete()
    RoleAssignment.objects.create(
        id=demo_id("role", persona),
        staff=user,
        role=person["role"],
        organisation_id=organisation_id,
        site_id=demo_id("site", person["site"]) if "site" in person else None,
        starts_at=STARTED,
        ends_at=ended or ENDS.get(persona),
    )
    return user


def _earlier(data: dict[str, Any], organisation: Any) -> list[AuditEvent]:
    """How the accounts began, and what else happened before the evening of the demo."""
    harbour, today = demo_id("site", "harbour-street"), clock.DEMO_EVENING
    rows = []

    def add(name: str, at: datetime, action: str, **more: Any) -> None:
        rows.append(
            AuditEvent(
                id=demo_id("event", name),
                at=at,
                action=action,
                organisation_id=organisation,
                **more,
            )
        )

    vera = demo_id("staff", "vera")
    for person in _staff(data):
        persona = person["persona"]
        about = {"staff_id": vera, "about_id": demo_id("staff", persona)}
        site = demo_id("site", person["site"]) if "site" in person else None
        add(f"made {persona}", STARTED, "account_made", **about)
        given = STARTED + timedelta(minutes=1)
        add(f"role {persona}", given, f"role_given:{person['role']}", site_id=site, **about)
    for name, at, action, persona, guest in (
        ("Wren", "18:38", "bed_held", "dana", "Wren"),
        ("Emil", "18:34", "bed_held", "dana", "Emil"),
        ("Ash", "08:00", "checked_out", "dana", "Ash"),
    ):
        moment = datetime.combine(today.date(), time.fromisoformat(at), UTC)
        staff, guest_id = demo_id("staff", persona), demo_id("guest", guest)
        add(name, moment, action, site_id=harbour, staff_id=staff, guest_id=guest_id)
    nine = datetime.combine(today.date(), time(9, 2), UTC)
    add("tomas", nine, "signed_in", staff_id=demo_id("staff", "tomas"))
    return rows


def seed_opened(data: dict[str, Any]) -> None:
    """Audit events stay after a reset, so each one is added once."""
    organisation = demo_id("organisation", slugify(data["organisation"]))
    AuditEvent.objects.bulk_create(_earlier(data, organisation), ignore_conflicts=True)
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
    data = core_demo.data()
    for person in _staff(data):
        if person["persona"] == persona and "lands_on" in person:
            user = StaffUser.objects.filter(id=demo_id("staff", persona)).first()
            if user:
                with rls.system():
                    roles = RoleAssignment.objects.filter(id=demo_id("role", persona))
                    works = roles.filter(ends_at=ENDS.get(persona)).exists()
                    if not (user.is_active and works) or user.first_password_until:
                        # Another visitor tried out the staff page. The demo goes on.
                        organisation = demo_id("organisation", slugify(data["organisation"]))
                        user = _account(person, organisation)
                return user, person["lands_on"]
    raise ApiError("unknown_persona", "There is no such person in the demo.")
