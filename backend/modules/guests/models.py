import uuid
from typing import ClassVar

from django.contrib.postgres.fields import ArrayField
from django.contrib.postgres.indexes import GinIndex
from django.core.serializers.json import DjangoJSONEncoder
from django.db import models

from modules.core import clock
from modules.guests.consent import Purpose, Recipient


class Need(models.TextChoices):
    LOWER_BUNK = "lower_bunk"
    STEP_FREE = "step_free"
    QUIET_SPOT = "quiet_spot"
    MEDICINE_FRIDGE = "medicine_fridge"
    PET = "pet"
    INTERPRETER = "interpreter"


class FoodNeed(models.TextChoices):
    """In the order of the screen."""

    NO_PORK = "no_pork"
    VEGETARIAN = "vegetarian"
    DIABETES = "diabetes"
    NO_NUTS = "no_nuts"
    SOFT_FOOD = "soft_food"


class Household(models.Model):
    """People who stay together. Its members may not be registered yet."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organisation = models.ForeignKey("access.Organisation", on_delete=models.PROTECT)
    name = models.CharField(max_length=80)
    adults = models.PositiveSmallIntegerField()
    children = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(default=clock.now)

    def __str__(self) -> str:
        return str(self.id)  # Never a name, because this text ends up in logs.


class Guest(models.Model):
    """Only a nickname is needed. Everything else can stay empty."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organisation = models.ForeignKey("access.Organisation", on_delete=models.PROTECT)
    nickname = models.CharField(max_length=80)
    legal_name = models.CharField(max_length=160, blank=True)
    birth_year = models.PositiveSmallIntegerField(null=True, blank=True)
    birth_year_about = models.BooleanField(default=False)
    speaks = models.CharField(max_length=160, blank=True)
    needs = ArrayField(
        models.CharField(max_length=20, choices=Need.choices), default=list, blank=True
    )
    # Counted for the kitchen only while the guest agrees and stays.
    food_needs = ArrayField(
        models.CharField(max_length=20, choices=FoodNeed.choices), default=list, blank=True
    )
    is_child = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=clock.now)
    household = models.ForeignKey(
        Household, on_delete=models.SET_NULL, null=True, blank=True, related_name="members"
    )
    # Set while this record is part of another one. Undoing the merge empties it again.
    merged_into = models.ForeignKey(
        "self", on_delete=models.CASCADE, null=True, blank=True, related_name="+"
    )
    # For the duplicate check only. A trigger empties it when a name changes, and a guest
    # without it is always compared. So a missing key never hides anybody.
    name_keys = ArrayField(models.TextField(), null=True, editable=False)
    name_keys_version = models.PositiveSmallIntegerField(default=0, editable=False)

    class Meta:
        indexes: ClassVar = [GinIndex(fields=["name_keys"], name="guests_by_name_keys")]

    def __str__(self) -> str:
        return str(self.id)


class GuestAlias(models.Model):
    """An earlier nickname."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    guest = models.ForeignKey(Guest, on_delete=models.CASCADE, related_name="aliases")
    nickname = models.CharField(max_length=80)

    def __str__(self) -> str:
        return str(self.id)


class Consent(models.Model):
    """One answer to one question. The newest answer to a question counts."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    guest = models.ForeignKey(Guest, on_delete=models.CASCADE, related_name="consents")
    purpose = models.CharField(max_length=30, choices=Purpose.choices)
    recipient = models.CharField(max_length=30, choices=Recipient.choices)
    agreed = models.BooleanField()
    answered_at = models.DateTimeField()
    # The last day. Empty for a yes that lasts while the guest stays, and for every no.
    ends_on = models.DateField(null=True, blank=True)

    def __str__(self) -> str:
        return str(self.id)


class KeptApart(models.Model):
    """Two guests who never sleep in one room. Nothing here says why, and no screen shows it."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # With names, because a merge only moves links that have one.
    one = models.ForeignKey(Guest, on_delete=models.CASCADE, related_name="apart_from")
    other = models.ForeignKey(Guest, on_delete=models.CASCADE, related_name="apart_from_too")
    made_at = models.DateTimeField(default=clock.now)

    class Meta:
        constraints: ClassVar = [
            models.CheckConstraint(condition=~models.Q(one=models.F("other")), name="two_guests")
        ]

    def __str__(self) -> str:
        return str(self.id)


class Merge(models.Model):
    """What one merge moved and changed, so that undo can put it back."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kept = models.ForeignKey(Guest, on_delete=models.CASCADE, related_name="+")
    merged = models.ForeignKey(Guest, on_delete=models.CASCADE, related_name="+")
    # Where it was made. Staff of that shelter may undo it.
    site_id = models.UUIDField()
    made_by = models.UUIDField(null=True)
    made_at = models.DateTimeField()
    undone_at = models.DateTimeField(null=True, blank=True)
    moved = models.JSONField(encoder=DjangoJSONEncoder)

    class Meta:
        indexes: ClassVar = [models.Index(fields=["kept", "undone_at"], name="merges_of_guest")]

    def __str__(self) -> str:
        return str(self.id)
