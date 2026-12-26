import uuid
from typing import Any, ClassVar

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager
from django.db import models
from django.db.models.functions import Lower


class StaffUserManager(BaseUserManager["StaffUser"]):
    def create_user(self, email: str, password: str | None = None, **extra: Any) -> "StaffUser":
        if not email:
            raise ValueError("A staff account needs an email address.")
        user = self.model(email=email.lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def get_by_natural_key(self, username: str | None) -> "StaffUser":
        return self.get(email=(username or "").lower())


class StaffUser(AbstractBaseUser):
    """A person who works for a shelter. What they may do comes from role assignments."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    name = models.CharField(max_length=120)
    is_active = models.BooleanField(default=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    # Set while someone still uses the password that an admin gave them. It opens nothing
    # except the page where they choose their own.
    first_password_until = models.DateTimeField(null=True, blank=True)
    # The Idempotency-Key that made this account. A repeat gives a new first password,
    # because the first one is never stored.
    made_with = models.CharField(max_length=140, unique=True, null=True, blank=True)

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = ["name"]

    objects = StaffUserManager()

    class Meta:
        constraints: ClassVar = [
            models.CheckConstraint(
                condition=models.Q(email=Lower("email")), name="staff_email_is_lower_case"
            )
        ]

    def __str__(self) -> str:
        return str(self.id)  # Never the name or email, because this ends up in logs.


class Role(models.TextChoices):
    INTAKE_WORKER = "intake_worker"
    CASE_WORKER = "case_worker"
    OUTREACH_WORKER = "outreach_worker"
    KITCHEN_LEAD = "kitchen_lead"
    VOLUNTEER = "volunteer"
    SHELTER_MANAGER = "shelter_manager"
    ORGANISATION_ADMIN = "organisation_admin"
    AUDITOR = "auditor"


# These only make sense at one site. The others may cover a whole organisation.
SITE_ROLES = (Role.INTAKE_WORKER, Role.CASE_WORKER, Role.KITCHEN_LEAD, Role.SHELTER_MANAGER)


class Organisation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=120)

    def __str__(self) -> str:
        return self.slug


class Site(models.Model):
    """One shelter. It has no address, so no answer can give one away.

    A volunteer gets the name of the shelter, and never one that is protected.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT)
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=120)
    protected = models.BooleanField(default=False)
    timezone = models.CharField(max_length=60, default="UTC")
    # From the other shelters. Empty if nobody measured it.
    minutes_by_van = models.PositiveSmallIntegerField(null=True, blank=True)
    # A shelter that is gone. Audit events still name it.
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints: ClassVar = [
            # Lets role assignments point at a site and its organisation together.
            models.UniqueConstraint(fields=["id", "organisation"], name="site_and_organisation")
        ]

    def __str__(self) -> str:
        return self.slug


class RoleAssignment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    staff = models.ForeignKey(StaffUser, on_delete=models.PROTECT, related_name="assignments")
    role = models.CharField(max_length=30, choices=Role.choices)
    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT)
    # Empty means every site of the organisation.
    site = models.ForeignKey(Site, on_delete=models.PROTECT, null=True, blank=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints: ClassVar = [
            models.CheckConstraint(
                condition=models.Q(site__isnull=False) | ~models.Q(role__in=SITE_ROLES),
                name="site_role_needs_a_site",
            ),
            models.CheckConstraint(
                condition=models.Q(ends_at__isnull=True)
                | models.Q(ends_at__gt=models.F("starts_at")),
                name="role_ends_after_it_starts",
            ),
        ]

    def __str__(self) -> str:
        return str(self.id)


class AuditEvent(models.Model):
    """Who did what, about which guest, when and why. The database refuses changes."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    at = models.DateTimeField()
    action = models.CharField(max_length=60)
    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT)
    site = models.ForeignKey(Site, on_delete=models.PROTECT, null=True, blank=True)
    staff = models.ForeignKey(StaffUser, on_delete=models.PROTECT, null=True, blank=True)
    # The person whose account or role changed.
    about = models.ForeignKey(
        StaffUser, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    guest_id = models.UUIDField(null=True, blank=True)
    household_id = models.UUIDField(null=True, blank=True)
    reason = models.TextField(blank=True)

    class Meta:
        indexes: ClassVar = [
            models.Index(fields=["organisation", "-at", "-id"], name="audit_newest_first"),
            models.Index(fields=["guest_id", "-at"], name="audit_of_a_guest"),
        ]

    def __str__(self) -> str:
        return str(self.id)


class PhoneNotice(models.Model):
    """Tells the managers of a shelter that an admin removed someone's phone, and why."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    site = models.ForeignKey(Site, on_delete=models.PROTECT)
    person = models.ForeignKey(StaffUser, on_delete=models.PROTECT, related_name="+")
    removed_by = models.ForeignKey(StaffUser, on_delete=models.PROTECT, related_name="+")
    how = models.CharField(max_length=300)
    at = models.DateTimeField()
    seen_at = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return str(self.id)
