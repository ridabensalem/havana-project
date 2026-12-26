import uuid
from typing import ClassVar

from django.contrib.postgres.fields import ArrayField
from django.db import models


class Gift(models.TextChoices):
    """In the order of the screen."""

    HOT_DRINK = "hot_drink"
    BLANKET = "blanket"
    COAT = "coat"
    SOCKS = "socks"
    HYGIENE_KIT = "hygiene_kit"


class ActionKind(models.TextChoices):
    CONTACT = "contact"
    ASK_AGAIN = "ask_again"


class ColdPlan(models.Model):
    """One night of extra care. The forecast opens and closes it from step 15 on."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organisation = models.ForeignKey(
        "access.Organisation", on_delete=models.PROTECT, related_name="+"
    )
    opened_at = models.DateTimeField()
    closed_at = models.DateTimeField(null=True, blank=True)
    lowest_temperature = models.DecimalField(max_digits=4, decimal_places=1)
    lowest_at = models.DateTimeField()

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(
                fields=["organisation"],
                condition=models.Q(closed_at__isnull=True),
                name="one_open_cold_plan",
            )
        ]

    def __str__(self) -> str:
        return str(self.id)


class Team(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organisation = models.ForeignKey(
        "access.Organisation", on_delete=models.PROTECT, related_name="+"
    )
    name = models.CharField(max_length=60)

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["organisation", "name"], name="team_name_once")
        ]

    def __str__(self) -> str:
        return self.name


class TeamMember(models.Model):
    """One team at a time. Someone without a team sees only their own records."""

    staff = models.OneToOneField(
        "access.StaffUser", on_delete=models.CASCADE, primary_key=True, related_name="+"
    )
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="members")

    def __str__(self) -> str:
        return str(self.staff_id)


class Contact(models.Model):
    """Someone whom a team met outside, as the newest accepted action describes them."""

    id = models.UUIDField(primary_key=True)  # Chosen by the phone, which may be offline.
    organisation = models.ForeignKey(
        "access.Organisation", on_delete=models.PROTECT, related_name="+"
    )
    team = models.ForeignKey(Team, on_delete=models.SET_NULL, null=True, related_name="+")
    made_by = models.UUIDField()
    name = models.CharField(max_length=80)
    place = models.CharField(max_length=120)
    gave = ArrayField(models.CharField(max_length=20, choices=Gift.choices), default=list)
    wants_bed = models.BooleanField(default=False)
    met_at = models.DateTimeField()
    # The action that this record shows now. A phone names the version that it changed.
    version = models.UUIDField()
    changed_by = models.UUIDField()
    changed_at = models.DateTimeField()
    # Only for someone who asked for a bed. Linking two guest records moves it along.
    guest = models.ForeignKey("guests.Guest", on_delete=models.SET_NULL, null=True, blank=True)
    asked_at = models.DateTimeField(null=True, blank=True)
    # The last bed they had when the team asked. It is no answer to this request.
    bed_before = models.UUIDField(null=True, blank=True)
    ride_with = models.ForeignKey(
        Team, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    ride_at = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return str(self.id)  # Never a name, because this text ends up in logs.


class SyncAction(models.Model):
    """One thing that someone did on a phone, stored once. Together they are the history."""

    id = models.UUIDField(primary_key=True)  # From the phone. A repeat finds this row.
    contact = models.ForeignKey(Contact, on_delete=models.CASCADE, related_name="actions")
    staff_id = models.UUIDField()
    kind = models.CharField(max_length=10, choices=ActionKind.choices)
    number = models.PositiveIntegerField()
    at = models.DateTimeField()  # The time on the phone.
    received_at = models.DateTimeField()
    # The version on the server that the phone knew, and its own unsent actions before this one.
    base = models.UUIDField(null=True, blank=True)
    before = ArrayField(models.UUIDField(), default=list)
    name = models.CharField(max_length=80, blank=True)
    place = models.CharField(max_length=120, blank=True)
    gave = ArrayField(models.CharField(max_length=20, choices=Gift.choices), default=list)
    wants_bed = models.BooleanField(default=False)
    result = models.CharField(
        max_length=10, choices=[("applied", "Applied"), ("conflict", "Conflict")]
    )
    # The later action that includes or decides this conflict.
    settled_by = models.UUIDField(null=True, blank=True)

    def __str__(self) -> str:
        return str(self.id)


class BedAsk(models.Model):
    """A bed request as one shelter sees it. It has all that the desk needs from outreach."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    contact = models.ForeignKey(Contact, on_delete=models.CASCADE, related_name="asks")
    site = models.ForeignKey("access.Site", on_delete=models.PROTECT, related_name="+")
    team_name = models.CharField(max_length=60, blank=True)
    name = models.CharField(max_length=80)
    place = models.CharField(max_length=120)
    met_at = models.DateTimeField()
    asked_at = models.DateTimeField()
    guest = models.ForeignKey("guests.Guest", on_delete=models.CASCADE)
    declined_at = models.DateTimeField(null=True, blank=True)
    declined_by = models.UUIDField(null=True, blank=True)

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["contact", "site"], name="one_ask_per_shelter")
        ]

    def __str__(self) -> str:
        return str(self.id)
