import uuid
from typing import ClassVar

from django.db import models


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
