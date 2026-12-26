import uuid
from datetime import time
from typing import ClassVar

from django.db import models
from django.db.models.functions import Lower


class Cook(models.TextChoices):
    OUR_KITCHEN = "our_kitchen"
    SPONSOR = "sponsor"
    NOBODY = "nobody"


class Unit(models.TextChoices):
    KG = "kg"
    LITRES = "litres"
    LOAVES = "loaves"
    TINS = "tins"
    PAIRS = "pairs"
    PIECES = "pieces"


class MovementKind(models.TextChoices):
    DELIVERY = "delivery"
    TAKEN_BACK = "taken_back"
    USED = "used"
    THROWN_AWAY = "thrown_away"
    COUNTED_WRONG = "counted_wrong"
    DELIVERY_NOT_RECORDED = "delivery_not_recorded"


class Row(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    site = models.ForeignKey("access.Site", on_delete=models.PROTECT, related_name="+")

    class Meta:
        abstract = True

    def __str__(self) -> str:
        return str(self.pk)


class MealPlan(Row):
    """One dinner. A day without a row has no cook yet."""

    date = models.DateField()
    cook = models.CharField(max_length=20, choices=Cook.choices, default=Cook.NOBODY)
    # A shop or a group. The page asks not to write a private person.
    sponsor = models.CharField(max_length=80, blank=True)
    menu = models.CharField(max_length=200, blank=True)
    dinner_at = models.TimeField(default=time(19, 30))
    spare = models.PositiveSmallIntegerField(default=0)

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["site", "date"], name="one_dinner_per_day")
        ]


class Item(Row):
    name = models.CharField(max_length=60)
    unit = models.CharField(max_length=20, choices=Unit.choices)
    daily_use = models.DecimalField(max_digits=9, decimal_places=2)
    # Its place in the public list of needs. Empty means that it is never public, because
    # someone may type a name that says something about a guest.
    public_place = models.PositiveSmallIntegerField(null=True, blank=True)
    # How much there is when the shelf is full. The public site asks for what is missing.
    full_stock = models.DecimalField(max_digits=9, decimal_places=2, null=True, blank=True)

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint("site", Lower("name"), name="item_once_per_site"),
            models.CheckConstraint(condition=models.Q(daily_use__gt=0), name="item_is_used"),
        ]


class Batch(Row):
    """How much is left is not stored. It is the sum of the movements."""

    item = models.ForeignKey(Item, on_delete=models.PROTECT, related_name="batches")
    code = models.CharField(max_length=30)
    use_by = models.DateField(null=True, blank=True)

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint("item", Lower("code"), name="batch_code_once_per_item")
        ]


class StockMovement(Row):
    """One line in the stock book. The database refuses to change it, also for the system."""

    batch = models.ForeignKey(Batch, on_delete=models.PROTECT, related_name="movements")
    kind = models.CharField(max_length=30, choices=MovementKind.choices)
    amount = models.DecimalField(max_digits=9, decimal_places=2)
    at = models.DateTimeField()
    staff = models.ForeignKey("access.StaffUser", on_delete=models.PROTECT, related_name="+")
    came_from = models.CharField(max_length=80, blank=True)
    # The wrong delivery that this line takes back. Possible once.
    undoes = models.OneToOneField(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="undone_by"
    )

    class Meta:
        indexes: ClassVar = [models.Index(fields=["site", "kind", "at"], name="deliveries_by_day")]
        constraints: ClassVar = [
            models.CheckConstraint(
                condition=models.Q(kind="taken_back", undoes__isnull=False)
                | (~models.Q(kind="taken_back") & models.Q(undoes__isnull=True)),
                name="only_taken_back_undoes",
            )
        ]
