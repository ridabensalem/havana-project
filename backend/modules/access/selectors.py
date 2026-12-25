from django.db.models import Q, QuerySet

from modules.access.actors import Actor, HeldRole, SiteName
from modules.access.models import AuditEvent, Role, RoleAssignment, Site, StaffUser
from modules.core import clock, rls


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
        sites = Site.objects.filter(organisation_id__in=organisation).exclude(pk=site_id)
        return [_site_name(site) for site in sites.order_by("name")]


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
                organisation_id__in={item.organisation_id for item in assignments}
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


def audit_events() -> QuerySet[AuditEvent]:
    """Row-level security keeps this inside the auditor's own organisation."""
    return AuditEvent.objects.select_related("staff", "site")
