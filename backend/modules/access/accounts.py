"""What an organisation admin does with staff, their roles and shelters.

Row-level security lets an admin write roles and shelters of their own organisation only.
"""

from collections.abc import Mapping
from datetime import datetime, time, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from allauth.mfa.models import Authenticator
from django.db import transaction
from django.db.models import F, Q, QuerySet
from django.http import Http404
from django.utils.text import slugify

from modules.access.actors import Actor, SiteName
from modules.access.models import (
    SITE_ROLES,
    AuditEvent,
    PhoneNotice,
    Role,
    RoleAssignment,
    Site,
    StaffUser,
)
from modules.access.passwords import first_password
from modules.access.services import record
from modules.core import clock, rls
from modules.core.errors import ApiError

ADMIN = Role.ORGANISATION_ADMIN
FIRST_PASSWORD_LASTS = timedelta(days=7)
CHANGES_AT_MOST = 6
# What the page of one person shows. It says nothing about their work with guests.
CHANGES = ("account_made", "account_ended", "phone_removed")


def organisation_of(actor: Actor) -> str:
    """An admin works in one organisation. With several, the first one counts."""
    return next(held.organisation_id for held in actor.held if held.role == ADMIN)


def admin_sites(actor: Actor) -> tuple[SiteName, ...]:
    return next(held.sites for held in actor.held if held.role == ADMIN)


def _people(organisation_id: str) -> QuerySet[StaffUser]:
    """Everyone who has or had a role here."""
    here = RoleAssignment.objects.filter(organisation_id=organisation_id).values("staff_id")
    return StaffUser.objects.filter(pk__in=here).order_by("name", "email")


def _find(actor: Actor, staff_id: UUID, *, lock: bool = False) -> StaffUser:
    people = _people(organisation_of(actor))
    if lock:
        people = people.select_for_update()
    person = people.filter(pk=staff_id).first()
    if person is None:
        raise Http404
    return person


def _current(organisation_id: str) -> QuerySet[RoleAssignment]:
    now = clock.now()
    return (
        RoleAssignment.objects.filter(organisation_id=organisation_id)
        .filter(Q(ends_at=None) | Q(ends_at__gt=now))
        .select_related("site")
        .order_by("starts_at", "role", "pk")
    )


def _shown_role(row: RoleAssignment) -> dict[str, Any]:
    return {
        "id": row.pk,
        "role": row.role,
        "site": row.site and row.site.slug,
        "starts_at": row.starts_at,
        "ends_at": row.ends_at,
    }


def _shown(person: StaffUser, roles: list[RoleAssignment]) -> dict[str, Any]:
    return {
        "id": person.pk,
        "name": person.name,
        "email": person.email,
        "ended_at": person.ended_at,
        "roles": [_shown_role(row) for row in roles],
    }


def _here(actor: Actor) -> dict[str, Any]:
    sites = admin_sites(actor)
    return {
        "now": clock.now(),
        "timezone": sites[0].timezone if sites else "UTC",
        "sites": [{"slug": site.slug, "name": site.name} for site in sites],
    }


def people(actor: Actor) -> dict[str, Any]:
    organisation_id = organisation_of(actor)
    roles: dict[UUID, list[RoleAssignment]] = {}
    for row in _current(organisation_id):
        roles.setdefault(row.staff_id, []).append(row)
    shown = [_shown(person, roles.get(person.pk, [])) for person in _people(organisation_id)]
    return {**_here(actor), "people": shown}


def person(actor: Actor, staff_id: UUID) -> dict[str, Any]:
    organisation_id = organisation_of(actor)
    found = _find(actor, staff_id)
    # The policy admin_accounts allows these lines of the audit trail and no others.
    rows = AuditEvent.objects.filter(organisation_id=organisation_id, about=found).filter(
        Q(action__in=CHANGES) | Q(action__startswith="role_")
    )
    changes = [
        {"action": row.action, "by": row.staff and row.staff.name, "at": row.at}
        for row in rows.select_related("staff").order_by("-at", "-pk")[:CHANGES_AT_MOST]
    ]
    return {
        **_here(actor),
        **_shown(found, list(_current(organisation_id).filter(staff=found))),
        "is_you": str(found.pk) == actor.staff_id,
        "has_phone": Authenticator.objects.filter(
            user=found, type=Authenticator.Type.TOTP
        ).exists(),
        "changes": changes,
    }


def _note(actor: Actor, action: str, about: StaffUser, site: Any = None, reason: str = "") -> None:
    record(
        action,
        organisation_id=organisation_of(actor),
        site_id=site,
        staff_id=actor.staff_id,
        about_id=about.pk,
        reason=reason,
    )


def _give(actor: Actor, to: StaffUser, body: Mapping[str, Any]) -> RoleAssignment:
    role, slug, until = Role(body["role"]), body["site"], body["until"]
    site = next((item for item in admin_sites(actor) if item.slug == slug), None)
    if role in SITE_ROLES and site is None:
        raise ApiError("site_needed", "Choose a shelter for this role.")
    if role not in SITE_ROLES:
        site = None
    now, ends = clock.now(), None
    if until:
        # The last day counts. The role ends when that day is over.
        zone = ZoneInfo(site.timezone if site else _here(actor)["timezone"])
        ends = datetime.combine(until + timedelta(days=1), time(), zone)
        if ends <= now:
            raise ApiError("day_passed", "This day has passed.")
    same = _current(organisation_of(actor)).filter(staff=to, role=role)
    same = same.filter(site_id=site.id) if site else same.filter(site=None)
    if same.exists():
        raise ApiError("has_role", "This person has this role already.", status=409)
    given = RoleAssignment.objects.create(
        staff=to,
        role=role,
        organisation_id=organisation_of(actor),
        site_id=site.id if site else None,
        starts_at=now,
        ends_at=ends,
    )
    _note(actor, f"role_given:{role.value}", to, site.id if site else None)
    return given


def _new_password(person: StaffUser) -> str:
    """Changing the password also ends every session of this person."""
    password = first_password()
    person.set_password(password)
    person.first_password_until = clock.real_now() + FIRST_PASSWORD_LASTS
    person.save(update_fields=["password", "first_password_until"])
    return password


def add_person(actor: Actor, body: Mapping[str, Any], key: str) -> dict[str, Any]:
    """The answer holds the first password. So it is not kept, and a repeat makes a new one."""
    if not 0 < len(key) <= 100:
        raise ApiError("key_needed", "Send an Idempotency-Key header of up to 100 characters.")
    made_with, email = f"{actor.staff_id}:{key}", body["email"].lower()
    before = StaffUser.objects.select_for_update().filter(made_with=made_with).first()
    if before and before.email == email and before.first_password_until:
        return {"id": before.pk, "name": before.name, "first_password": _new_password(before)}
    if StaffUser.objects.filter(email=email).exists():
        raise ApiError("email_taken", "Someone has an account with this email.", status=409)
    made = StaffUser.objects.create_user(email, None, name=body["name"], made_with=made_with)
    _note(actor, "account_made", made)
    _give(actor, made, body)
    return {"id": made.pk, "name": made.name, "first_password": _new_password(made)}


def give_role(actor: Actor, staff_id: UUID, body: Mapping[str, Any]) -> None:
    person = _find(actor, staff_id, lock=True)
    if person.ended_at:
        raise ApiError("account_ended", "This account has ended.", status=409)
    _give(actor, person, body)


def _end(row: RoleAssignment) -> None:
    row.ends_at = clock.now()
    # A role may not end the moment it began, as when the demo clock stands still.
    row.starts_at = min(row.starts_at, row.ends_at - timedelta(microseconds=1))
    row.save(update_fields=["starts_at", "ends_at"])


def _not_yourself(actor: Actor, staff_id: UUID) -> None:
    """So an organisation never loses its last admin by accident."""
    if str(staff_id) == actor.staff_id:
        raise ApiError("yourself", "Ask another admin to do this for you.", status=409)


def end_role(actor: Actor, role_id: UUID) -> None:
    row = RoleAssignment.objects.filter(pk=role_id, organisation_id=organisation_of(actor)).first()
    if row is None:
        raise Http404
    if row.role == ADMIN:
        _not_yourself(actor, row.staff_id)
    if row.ends_at is None or row.ends_at > clock.now():
        _end(row)
        _note(actor, f"role_ended:{row.role}", _find(actor, row.staff_id), row.site_id)


def _only_ours(actor: Actor, person: StaffUser) -> None:
    """Another organisation may still need this account."""
    now = clock.now()
    with rls.system():
        others = RoleAssignment.objects.filter(staff=person).exclude(
            organisation_id=organisation_of(actor)
        )
        if others.filter(Q(ends_at=None) | Q(ends_at__gt=now)).exists():
            raise ApiError("works_elsewhere", "Another organisation uses this account.", status=409)


def remove_phone(actor: Actor, staff_id: UUID, how: str) -> dict[str, Any]:
    _not_yourself(actor, staff_id)
    person = _find(actor, staff_id, lock=True)
    if person.ended_at:
        raise ApiError("account_ended", "This account has ended.", status=409)
    _only_ours(actor, person)
    Authenticator.objects.filter(user=person).delete()
    password = _new_password(person)
    _note(actor, "phone_removed", person, reason=how)
    sites = _current(organisation_of(actor)).filter(staff=person).exclude(site=None)
    with rls.system():
        PhoneNotice.objects.bulk_create(
            PhoneNotice(
                site_id=site_id,
                person=person,
                removed_by_id=actor.staff_id,
                how=how,
                at=clock.now(),
            )
            for site_id in set(sites.values_list("site_id", flat=True))
        )
    return {"id": person.pk, "name": person.name, "first_password": password}


def end_account(actor: Actor, staff_id: UUID) -> None:
    _not_yourself(actor, staff_id)
    person = _find(actor, staff_id, lock=True)
    if person.ended_at:
        return
    _only_ours(actor, person)
    for row in _current(organisation_of(actor)).filter(staff=person):
        _end(row)
    person.is_active, person.ended_at = False, clock.now()
    person.first_password_until = None
    person.set_unusable_password()  # This also ends every session.
    person.save(update_fields=["is_active", "ended_at", "first_password_until", "password"])
    Authenticator.objects.filter(user=person).delete()
    _note(actor, "account_ended", person)


def add_site(actor: Actor, body: Mapping[str, Any]) -> Site:
    first = slugify(body["name"])[:40].strip("-") or "shelter"
    if first == "new":  # The page to add a shelter has this address.
        first = "new-shelter"
    slug, number = first, 1
    with rls.system():  # The slugs of other organisations count too.
        while Site.objects.filter(slug=slug).exists():
            number += 1
            slug = f"{first}-{number}"
    site = Site.objects.create(
        organisation_id=organisation_of(actor),
        slug=slug,
        name=body["name"],
        protected=body["protected"],
        timezone=body["timezone"],
        minutes_by_van=body["minutes_by_van"],
    )
    record(
        "shelter_added",
        organisation_id=site.organisation_id,
        site_id=site.pk,
        staff_id=actor.staff_id,
    )
    return site


def phone_notices(actor: Actor) -> list[dict[str, Any]]:
    """For managers. Row-level security keeps this to their shelters."""
    rows = PhoneNotice.objects.filter(
        site_id__in=actor.site_ids(Role.SHELTER_MANAGER), seen_at=None
    )
    shown = rows.order_by("at", "pk").values(
        "id", "how", "at", name=F("person__name"), by=F("removed_by__name")
    )
    return [dict(row) for row in shown]


def saw_phone_notice(actor: Actor, notice_id: UUID) -> None:
    rows = PhoneNotice.objects.filter(
        pk=notice_id, site_id__in=actor.site_ids(Role.SHELTER_MANAGER)
    )
    if not rows.exists():
        raise Http404
    rows.filter(seen_at=None).update(seen_at=clock.now())


@transaction.atomic
def choose_password(user: StaffUser, password: str) -> None:
    user.set_password(password)
    user.first_password_until = None
    user.save(update_fields=["password", "first_password_until"])
