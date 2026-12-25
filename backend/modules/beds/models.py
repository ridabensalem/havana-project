import uuid
from typing import ClassVar

from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import ArrayField, DateTimeRangeField, RangeOperators
from django.db import models
from django.db.models import Q


class RoomKind(models.TextChoices):
    MEN = "men"
    WOMEN = "women"
    FAMILY = "family"
    STEP_FREE = "step_free"


class BedState(models.TextChoices):
    READY = "ready"
    CLEANING = "cleaning"
    CLOSED = "closed"


class Kind(models.TextChoices):
    HOLD = "hold"
    STAY = "stay"


class Bunk(models.TextChoices):
    LOWER = "lower"
    UPPER = "upper"


class Source(models.TextChoices):
    AT_DOOR = "at_door"
    OUTREACH = "outreach"
    WAITING_LIST = "waiting_list"


class Room(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    site = models.ForeignKey("access.Site", on_delete=models.PROTECT)
    name = models.CharField(max_length=60)
    kind = models.CharField(max_length=20, choices=RoomKind.choices)

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["site", "name"], name="room_name_once_per_site")
        ]

    def __str__(self) -> str:
        return self.name


class Bed(models.Model):
    """Free, held and occupied are not stored. They follow from the allocations."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    room = models.ForeignKey(Room, on_delete=models.PROTECT, related_name="beds")
    label = models.CharField(max_length=20)
    state = models.CharField(max_length=20, choices=BedState.choices, default=BedState.READY)
    closed_reason = models.CharField(max_length=40, blank=True)
    # Empty or false means that nobody recorded it, not that it is not so.
    bunk = models.CharField(max_length=10, choices=Bunk.choices, blank=True)
    near_toilets = models.BooleanField(default=False)
    quiet = models.BooleanField(default=False)

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["room", "label"], name="bed_label_once_per_room")
        ]

    def __str__(self) -> str:
        return self.label


class Allocation(models.Model):
    """A hold or a stay. Both occupy a bed, so one constraint protects both."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    bed = models.ForeignKey(Bed, on_delete=models.PROTECT, related_name="allocations")
    guest = models.ForeignKey("guests.Guest", on_delete=models.PROTECT, null=True, blank=True)
    household = models.ForeignKey(
        "guests.Household", on_delete=models.PROTECT, null=True, blank=True
    )
    kind = models.CharField(max_length=10, choices=Kind.choices)
    period = DateTimeRangeField()
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints: ClassVar = [
            ExclusionConstraint(
                name="bed_taken",
                expressions=[
                    ("bed", RangeOperators.EQUAL),
                    ("period", RangeOperators.OVERLAPS),
                ],
                condition=Q(cancelled_at__isnull=True),
                violation_error_message="These times overlap.",
            ),
            ExclusionConstraint(
                name="guest_has_bed",
                expressions=[
                    ("guest", RangeOperators.EQUAL),
                    ("period", RangeOperators.OVERLAPS),
                ],
                condition=Q(cancelled_at__isnull=True),
                violation_error_message="These times overlap.",
            ),
            models.CheckConstraint(
                condition=Q(guest__isnull=False, household__isnull=True)
                | Q(guest__isnull=True, household__isnull=False),
                name="one_guest_or_one_household",
            ),
            # An empty range overlaps nothing, so it would get past the two rules above.
            models.CheckConstraint(
                condition=Q(period__isempty=False), name="allocation_takes_time"
            ),
        ]

    def __str__(self) -> str:
        return str(self.id)


class WaitlistEntry(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    site = models.ForeignKey("access.Site", on_delete=models.PROTECT)
    guest = models.ForeignKey("guests.Guest", on_delete=models.PROTECT, null=True, blank=True)
    household = models.ForeignKey(
        "guests.Household", on_delete=models.PROTECT, null=True, blank=True
    )
    # The kinds of room that suit them. Empty if nobody has asked yet.
    fits = ArrayField(models.CharField(max_length=20, choices=RoomKind.choices))
    source = models.CharField(max_length=20, choices=Source.choices, blank=True)
    since = models.DateTimeField(null=True, blank=True)
    coming_by_van = models.BooleanField(default=False)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints: ClassVar = [
            models.CheckConstraint(
                condition=Q(guest__isnull=False, household__isnull=True)
                | Q(guest__isnull=True, household__isnull=False),
                name="waiting_guest_or_household",
            )
        ]

    def __str__(self) -> str:
        return str(self.id)
