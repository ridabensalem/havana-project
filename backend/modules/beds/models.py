import uuid
from typing import ClassVar
from uuid import UUID

from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import ArrayField, DateTimeRangeField, RangeOperators
from django.db import models
from django.db.models import Q


class RoomKind(models.TextChoices):
    MEN = "men"
    WOMEN = "women"
    FAMILY = "family"
    STEP_FREE = "step_free"
    # Extra beds on a cold night, for any single guest. It is no answer to "which room suits?".
    EXTRA = "extra"


ROOMS_THAT_SUIT = [choice for choice in RoomKind.choices if choice[0] != RoomKind.EXTRA]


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


class ClosedReason(models.TextChoices):
    REPAIR = "repair"
    PESTS = "pests"
    STAFF = "staff"
    OTHER = "other"


class Direction(models.TextChoices):
    IN = "in"
    OUT = "out"


class Destination(models.TextChoices):
    OWN_HOME = "own_home"
    FAMILY_OR_FRIENDS = "family_or_friends"
    ANOTHER_SHELTER = "another_shelter"
    HOSPITAL = "hospital"
    NOT_SAID = "not_said"


# In the order of the screen.
STEPS: dict[Direction, tuple[str, ...]] = {
    Direction.IN: (
        "bed_shown",
        "locker_key_given",
        "warm_clothes_offered",
        "food_needs_asked",
        "house_rules_explained",
    ),
    Direction.OUT: (
        "belongings_collected",
        "locker_key_returned",
        "welcome_home_kit_given",
        "follow_up_visit_agreed",
    ),
}
# With another bed, these must be done again.
STEPS_ABOUT_THE_BED = {"bed_shown", "locker_key_given", "locker_key_returned"}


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


class ExtraSpace(models.Model):
    """Where a shelter can open extra beds on a cold night, and how many are ready."""

    site = models.OneToOneField(
        "access.Site", on_delete=models.CASCADE, primary_key=True, related_name="+"
    )
    place = models.CharField(max_length=60)
    at_most = models.PositiveSmallIntegerField()
    ready = models.PositiveSmallIntegerField(default=0)
    # The room with these beds on the bed board. A manager puts it there.
    room = models.OneToOneField(
        Room, on_delete=models.SET_NULL, null=True, blank=True, related_name="extra_space"
    )
    on_board = models.BooleanField(default=False)

    class Meta:
        constraints: ClassVar = [
            models.CheckConstraint(
                condition=Q(ready__lte=models.F("at_most")), name="extra_beds_fit"
            )
        ]

    def __str__(self) -> str:
        return str(self.pk)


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
    # The day a guest plans to leave, and where to. Checking out saves the real answer.
    leaves_on = models.DateField(null=True, blank=True)
    going_to = models.CharField(max_length=20, choices=Destination.choices, blank=True)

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

    @property
    def who_id(self) -> UUID:
        return _who(self.guest_id, self.household_id)


class WaitlistEntry(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    site = models.ForeignKey("access.Site", on_delete=models.PROTECT)
    guest = models.ForeignKey("guests.Guest", on_delete=models.PROTECT, null=True, blank=True)
    household = models.ForeignKey(
        "guests.Household", on_delete=models.PROTECT, null=True, blank=True
    )
    # The kinds of room that suit them. Empty if nobody has asked yet.
    fits = ArrayField(models.CharField(max_length=20, choices=ROOMS_THAT_SUIT))
    source = models.CharField(max_length=20, choices=Source.choices, blank=True)
    since = models.DateTimeField(null=True, blank=True)
    coming_by_van = models.BooleanField(default=False)
    expected_at = models.DateTimeField(null=True, blank=True)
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

    @property
    def who_id(self) -> UUID:
        return _who(self.guest_id, self.household_id)


class Checklist(models.Model):
    """The steps done for one arrival or departure. Saved one by one, for the next worker."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    site = models.ForeignKey("access.Site", on_delete=models.PROTECT)
    guest = models.ForeignKey("guests.Guest", on_delete=models.CASCADE, null=True, blank=True)
    household = models.ForeignKey(
        "guests.Household", on_delete=models.CASCADE, null=True, blank=True
    )
    direction = models.CharField(max_length=5, choices=Direction.choices)
    steps = ArrayField(models.CharField(max_length=40), default=list)
    changed_at = models.DateTimeField()
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints: ClassVar = [
            models.CheckConstraint(
                condition=Q(guest__isnull=False, household__isnull=True)
                | Q(guest__isnull=True, household__isnull=False),
                name="steps_of_guest_or_household",
            )
        ]

    def __str__(self) -> str:
        return str(self.id)

    @property
    def who_id(self) -> UUID:
        return _who(self.guest_id, self.household_id)


def _who(guest_id: UUID | None, household_id: UUID | None) -> UUID:
    who = guest_id or household_id
    assert who  # noqa: S101 The database guarantees one of the two.
    return who


class NightCount(models.Model):
    """What one night looked like, in numbers and without anybody in it.

    Written before the guests of that night are deleted, so that the reports stay right.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    site = models.ForeignKey("access.Site", on_delete=models.PROTECT, related_name="+")
    night = models.DateField()
    beds = models.PositiveIntegerField()
    people = models.PositiveIntegerField()
    # People on the list of this shelter who got no bed that night. Only the forecast uses it.
    waiting = models.PositiveIntegerField(default=0)
    # Minutes from asking for a bed to getting one, for each guest who got one that day.
    waits = ArrayField(models.PositiveIntegerField(), default=list)

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["site", "night"], name="one_count_per_night")
        ]

    def __str__(self) -> str:
        return str(self.id)
