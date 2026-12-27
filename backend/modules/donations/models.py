import uuid
from typing import ClassVar

from django.db import models

from modules.kitchen.api import Unit


class Pledge(models.Model):
    """Someone promised to bring something. There is no name, only a number to say at the door."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=10, unique=True)
    # The public name of the need. Several shelters may need the same.
    need = models.SlugField(max_length=80)
    amount = models.PositiveIntegerField()
    created_at = models.DateTimeField()
    # From this day on we ask others again.
    until = models.DateField()
    # They brought it. From then on it is a gift, and no promise any more.
    delivered_at = models.DateTimeField(null=True, blank=True)
    # Sent again with the same key, a promise counts once.
    request_key = models.CharField(max_length=100, unique=True)

    class Meta:
        indexes: ClassVar = [models.Index(fields=["need", "until"], name="open_pledges")]

    def __str__(self) -> str:
        return self.code


class Receipt(models.Model):
    """One gift, of money or of things. It never says who gave it or who got something from it."""

    number = models.CharField(primary_key=True, max_length=20)
    organisation = models.ForeignKey(
        "access.Organisation", on_delete=models.PROTECT, related_name="+"
    )
    given_on = models.DateField()
    made_at = models.DateTimeField()
    # Money in cents, or else things.
    cents = models.PositiveIntegerField(null=True, blank=True)
    # The number that the payment company gave this payment. One payment makes one receipt.
    payment_ref = models.CharField(max_length=100, unique=True, null=True, blank=True)
    what = models.CharField(max_length=80, blank=True)
    amount = models.PositiveIntegerField(null=True, blank=True)
    unit = models.CharField(max_length=20, choices=Unit.choices, blank=True)
    pledge = models.OneToOneField(Pledge, on_delete=models.PROTECT, null=True, blank=True)
    received_by = models.ForeignKey(
        "access.StaffUser", on_delete=models.PROTECT, null=True, related_name="+"
    )
    # Only the example gift has it. Nobody counts dinners per gift.
    dinners = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        constraints: ClassVar = [
            models.CheckConstraint(
                condition=models.Q(cents__gt=0, amount=None, what="")
                | (models.Q(cents=None, amount__gt=0) & ~models.Q(what="")),
                name="money_or_things",
            )
        ]

    def __str__(self) -> str:
        return self.number


class Purchase(models.Model):
    """Something we bought with gifts. Everyone who gave part of it can read what it was."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organisation = models.ForeignKey(
        "access.Organisation", on_delete=models.PROTECT, related_name="+"
    )
    site = models.ForeignKey("access.Site", on_delete=models.PROTECT, related_name="+")
    what = models.CharField(max_length=80)
    cents = models.PositiveIntegerField()
    bought_on = models.DateField()
    made_by = models.ForeignKey("access.StaffUser", on_delete=models.PROTECT, related_name="+")

    def __str__(self) -> str:
        return str(self.pk)


class Share(models.Model):
    """How many cents of a gift went into a purchase.

    The database checks that the shares of a purchase are its price, and that a gift is never
    used up twice.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    purchase = models.ForeignKey(Purchase, on_delete=models.CASCADE, related_name="shares")
    receipt = models.ForeignKey(Receipt, on_delete=models.PROTECT, related_name="shares")
    cents = models.PositiveIntegerField()

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["purchase", "receipt"], name="one_share_per_gift"),
            models.CheckConstraint(condition=models.Q(cents__gt=0), name="share_is_money"),
        ]

    def __str__(self) -> str:
        return str(self.pk)
