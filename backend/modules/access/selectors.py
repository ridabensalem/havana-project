from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from django.db.models import Q, QuerySet

from modules.access.actors import Actor, HeldRole, SiteName
from modules.access.models import AuditEvent, Organisation, Role, RoleAssignment, Site, StaffUser
from modules.core import clock, rls

SHOWN_AT_MOST = 6


def _site_name(site: Site) -> SiteName:
    return SiteName(
        id=str(site.pk),
        slug=site.slug,
        name=site.name,
        organisation_id=str(site.organisation_id),
        protected=site.protected,
        timezone=site.timezone,
        minutes_by_van=site.minutes_by_van,
    )


def other_sites(site_id: str) -> list[SiteName]:
    """The other sites of the same organisation. Staff cannot read these rows themselves."""
    with rls.system():
        organisation = Site.objects.values("organisation_id").filter(pk=site_id)
        sites = Site.objects.filter(organisation_id__in=organisation, closed_at=None).exclude(
            pk=site_id
        )
        return [_site_name(site) for site in sites.order_by("name")]


def organisations() -> dict[str, tuple[SiteName, ...]]:
    """Every organisation with its shelters. For background jobs, which act as the system."""
    found: dict[str, tuple[SiteName, ...]] = {
        str(pk): () for pk in Organisation.objects.values_list("pk", flat=True)
    }
    for site in Site.objects.filter(closed_at=None).order_by("name"):
        found[str(site.organisation_id)] += (_site_name(site),)
    return found


def organisation_by_slug(slug: str) -> UUID | None:
    return Organisation.objects.filter(slug=slug).values_list("pk", flat=True).first()


def load_actor(user: StaffUser) -> Actor:
    """Read a person's roles. The system asks, because we do not know their rights yet."""
    now = clock.now()
    with rls.system():
        assignments = list(
            RoleAssignment.objects.filter(staff=user, starts_at__lte=now)
            .filter(Q(ends_at__isnull=True) | Q(ends_at__gt=now))
            .order_by("starts_at", "role", "id")
        )
        sites = list(
            Site.objects.filter(
                organisation_id__in={item.organisation_id for item in assignments},
                closed_at=None,
            ).order_by("name")
        )
    held = tuple(
        HeldRole(
            role=Role(item.role),
            organisation_id=str(item.organisation_id),
            organisation_wide=item.site_id is None,
            sites=tuple(
                _site_name(site)
                for site in sites
                if site.pk == item.site_id
                or (item.site_id is None and site.organisation_id == item.organisation_id)
            ),
        )
        for item in assignments
    )
    return Actor(staff_id=str(user.pk), name=user.name, held=held)


def find_staff(email: str) -> StaffUser | None:
    return StaffUser.objects.filter(email__iexact=email).first()


def audit_events() -> QuerySet[AuditEvent]:
    """Row-level security keeps this inside the auditor's own organisation."""
    return AuditEvent.objects.select_related("staff", "site", "about")


def _audited(actor: Actor) -> tuple[SiteName, ...]:
    return next((held.sites for held in actor.held if held.role == Role.AUDITOR), ())


def _zone(actor: Actor) -> str:
    sites = _audited(actor)
    return sites[0].timezone if sites else "UTC"


def filtered_events(actor: Actor, query: Mapping[str, Any]) -> QuerySet[AuditEvent]:
    found, zone = audit_events(), ZoneInfo(_zone(actor))
    if action := query.get("action"):
        found = found.filter(Q(action=action) | Q(action__startswith=f"{action}:"))
    if site := query.get("site"):
        found = found.filter(site__slug=site)
    if staff := query.get("staff"):
        found = found.filter(staff_id=staff)
    if since := query.get("since"):
        found = found.filter(at__gte=datetime.combine(since, time(), zone))
    if until := query.get("until"):
        found = found.filter(at__lt=datetime.combine(until + timedelta(days=1), time(), zone))
    return found


def audit_filters(actor: Actor) -> dict[str, Any]:
    """Only what is in the trail, so that every choice can find something."""
    actions = audit_events().order_by().values_list("action", flat=True).distinct()
    staff = StaffUser.objects.filter(
        pk__in=audit_events().order_by().values("staff_id").distinct()
    ).order_by("name", "pk")
    return {
        "now": clock.now(),
        "timezone": _zone(actor),
        "actions": sorted({action.partition(":")[0] for action in actions}),
        "sites": _audited(actor),
        "staff": list(staff.values("id", "name")),
    }


def staff_names(ids: Iterable[UUID]) -> dict[UUID, str]:
    """In the order of the ids."""
    ids = list(ids)
    names = dict(StaffUser.objects.filter(pk__in=ids).values_list("pk", "name"))
    return {key: names[key] for key in ids}


def staff_on_duty(organisation_id: str, roles: Collection[Role]) -> dict[UUID, set[str]]:
    """Everyone who has one of these roles today, with those roles. Call it as the system."""
    now = clock.now()
    rows = RoleAssignment.objects.filter(
        Q(ends_at__isnull=True) | Q(ends_at__gt=now),
        Q(site=None) | Q(site__closed_at=None),
        organisation_id=organisation_id,
        role__in=roles,
        starts_at__lte=now,
        staff__is_active=True,
    )
    found: dict[UUID, set[str]] = {}
    for staff_id, role in rows.values_list("staff_id", "role"):
        found.setdefault(staff_id, set()).add(role)
    return found


def staff_with_role(role: Role, site_id: str) -> dict[UUID, str]:
    """Who has this role at this site today, by name. The system asks for them."""
    now = clock.now()
    with rls.system():
        rows = (
            RoleAssignment.objects.filter(role=role, starts_at__lte=now, staff__is_active=True)
            .filter(Q(ends_at__isnull=True) | Q(ends_at__gt=now))
            .filter(site_id=site_id)
            .order_by("staff__name", "staff_id")
        )
        return dict(rows.values_list("staff_id", "staff__name"))


@dataclass(frozen=True)
class Opened:
    name: str
    action: str
    at: datetime


def who_opened(
    guest_id: UUID, actions: Collection[str], *, not_now: tuple[str, str, datetime]
) -> list[Opened]:
    """The last time of each person, newest first. Row-level security limits it to my cases.

    `not_now` leaves out one action of one person since a moment: their visit right now.
    """
    staff_id, action, since = not_now
    rows = (
        AuditEvent.objects.filter(guest_id=guest_id, action__in=list(actions), staff__isnull=False)
        .exclude(staff_id=UUID(staff_id), action=action, at__gt=since)
        .order_by("staff_id", "-at", "-id")
        .distinct("staff_id")
        .values_list("staff__name", "action", "at")
    )
    found = [Opened(*row) for row in rows]
    return sorted(found, key=lambda item: item.at, reverse=True)[:SHOWN_AT_MOST]
