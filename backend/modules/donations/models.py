import uuid
from typing import ClassVar

from django.db import models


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
    # Sent again with the same key, a promise counts once.
    request_key = models.CharField(max_length=100, unique=True)

    class Meta:
        indexes: ClassVar = [models.Index(fields=["need", "until"], name="open_pledges")]

    def __str__(self) -> str:
        return self.code


class Receipt(models.Model):
    """Simple data until step 16: what one gift paid for. It never says who gave or got it."""

    number = models.CharField(primary_key=True, max_length=20)
    euros = models.PositiveIntegerField()
    given_on = models.DateField()
    # [{"what": "20 kg of red lentils", "euros": 38}]
    paid_for = models.JSONField()
    dinners = models.PositiveIntegerField()

    def __str__(self) -> str:
        return self.number
