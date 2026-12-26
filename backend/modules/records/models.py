import uuid

from django.db import models


class KeepingRules(models.Model):
    """How many months an organisation keeps its records. Without a row, these numbers count."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organisation = models.OneToOneField(
        "access.Organisation", on_delete=models.PROTECT, related_name="+"
    )
    guests = models.PositiveSmallIntegerField(default=24)
    cases = models.PositiveSmallIntegerField(default=12)
    never_stayed = models.PositiveSmallIntegerField(default=3)

    def __str__(self) -> str:
        return str(self.id)
