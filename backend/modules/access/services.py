from uuid import UUID

from django.contrib.auth.password_validation import validate_password
from django.db import transaction

from modules.access.models import (
    AuditEvent,
    Organisation,
    Role,
    RoleAssignment,
    Site,
    StaffUser,
)
from modules.access.selectors import load_actor
from modules.core import clock, rls

Id = UUID | str


def record(
    action: str,
    *,
    organisation_id: Id,
    staff_id: Id | None = None,
    site_id: Id | None = None,
    guest_id: Id | None = None,
    household_id: Id | None = None,
    about_id: Id | None = None,
    reason: str = "",
) -> None:
    """Add an audit event in the current transaction. Never put a name in `action`."""
    with rls.system():
        AuditEvent.objects.create(
            at=clock.now(),
            action=action,
            organisation_id=organisation_id,
            staff_id=staff_id,
            site_id=site_id,
            guest_id=guest_id,
            household_id=household_id,
            about_id=about_id,
            reason=reason,
        )


def record_for_staff(action: str, user: StaffUser) -> None:
    """Record something about an account in each organisation it belongs to."""
    for organisation_id in load_actor(user).context().organisations:
        record(action, organisation_id=organisation_id, staff_id=user.pk)


@transaction.atomic
def create_staff(
    *, email: str, name: str, password: str, role: Role, organisation: str, site: str | None
) -> StaffUser:
    validate_password(password, StaffUser(email=email, name=name))
    with rls.system():
        in_organisation = Organisation.objects.get(slug=organisation)
        at_site = Site.objects.get(slug=site, organisation=in_organisation) if site else None
        user = StaffUser.objects.create_user(email, password, name=name)
        RoleAssignment.objects.create(
            staff=user,
            role=role,
            organisation=in_organisation,
            site=at_site,
            starts_at=clock.now(),
        )
        record("staff_created", organisation_id=in_organisation.pk, staff_id=user.pk)
    return user
