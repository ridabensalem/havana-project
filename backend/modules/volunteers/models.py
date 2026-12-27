import uuid
from typing import ClassVar

from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeOperators
from django.db import models
from django.db.models import F, Q


class Skill(models.TextChoices):
    FOOD_HYGIENE = "food_hygiene"
    DRIVING = "driving"


class Language(models.TextChoices):
    """The languages of the public site. Emails come in the one of the form."""

    ENGLISH = "en"
    ARABIC = "ar"
    FRENCH = "fr"


class Outcome(models.TextChoices):
    """What happened when someone pressed the link in the email."""

    TAKEN = "taken"
    CLASH = "clash"
    FULL = "full"
    OVER = "over"


class Row(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True

    def __str__(self) -> str:
        return str(self.pk)  # Never a name or email, because this ends up in logs.


class Shift(Row):
    """Everyone can read this on the public site, unless the shelter is protected."""

    site = models.ForeignKey("access.Site", on_delete=models.PROTECT, related_name="+")
    # The public name in addresses, instead of the id.
    code = models.SlugField(max_length=120, unique=True)
    name = models.CharField(max_length=80)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    places = models.PositiveSmallIntegerField()
    # Empty means that no experience is needed.
    skill = models.CharField(max_length=20, choices=Skill.choices, blank=True)
    on_arrival = models.CharField(max_length=200, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey("access.StaffUser", on_delete=models.PROTECT, related_name="+")

    class Meta:
        constraints: ClassVar = [
            models.CheckConstraint(
                condition=Q(ends_at__gt=F("starts_at")), name="shift_ends_after_it_starts"
            ),
            models.CheckConstraint(condition=Q(places__gt=0), name="shift_has_places"),
        ]


class Volunteer(Row):
    """Exists after the first pressed link, until 30 days after the last shift."""

    name = models.CharField(max_length=80)
    # Always in small letters, so that one person is one volunteer.
    email = models.EmailField(unique=True)
    language = models.CharField(max_length=2, choices=Language.choices, default=Language.ENGLISH)
    created_at = models.DateTimeField()


class HeldSkill(Row):
    """The volunteer says it. A manager looks at the paper."""

    volunteer = models.ForeignKey(Volunteer, on_delete=models.CASCADE, related_name="skills")
    skill = models.CharField(max_length=20, choices=Skill.choices)
    seen_at = models.DateTimeField(null=True, blank=True)
    seen_by = models.ForeignKey(
        "access.StaffUser", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["volunteer", "skill"], name="skill_once")
        ]


class Signup(Row):
    shift = models.ForeignKey(Shift, on_delete=models.PROTECT, related_name="signups")
    volunteer = models.ForeignKey(Volunteer, on_delete=models.CASCADE, related_name="signups")
    # The same times as the shift, because a constraint can only look at one table.
    period = DateTimeRangeField()
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints: ClassVar = [
            ExclusionConstraint(
                name="one_shift_at_a_time",
                expressions=[
                    ("volunteer", RangeOperators.EQUAL),
                    ("period", RangeOperators.OVERLAPS),
                ],
                condition=Q(ended_at__isnull=True),
                violation_error_message="These times overlap.",
            )
        ]


class Link(Row):
    """The link in an email. Only a fingerprint of its key is stored."""

    fingerprint = models.CharField(max_length=64, unique=True)
    email = models.EmailField()
    name = models.CharField(max_length=80, blank=True)
    # Empty for a new link to the own shifts.
    shift = models.ForeignKey(Shift, on_delete=models.CASCADE, null=True, blank=True)
    has_skill = models.BooleanField(default=False)
    language = models.CharField(max_length=2, choices=Language.choices, default=Language.ENGLISH)
    created_at = models.DateTimeField()
    # We asked them to help on a night shift. It lasts until the shift starts.
    is_offer = models.BooleanField(default=False)
    used_at = models.DateTimeField(null=True, blank=True)
    outcome = models.CharField(max_length=10, choices=Outcome.choices, blank=True)
