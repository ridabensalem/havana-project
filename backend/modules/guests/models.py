import uuid

from django.db import models


class Household(models.Model):
    """People who stay together. Its members may not be registered yet."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organisation = models.ForeignKey("access.Organisation", on_delete=models.PROTECT)
    name = models.CharField(max_length=80)
    adults = models.PositiveSmallIntegerField()
    children = models.PositiveSmallIntegerField(default=0)

    def __str__(self) -> str:
        return str(self.id)  # Never a name, because this text ends up in logs.


class Guest(models.Model):
    """A nickname is enough to get a bed. Step 6 adds the optional answers."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organisation = models.ForeignKey("access.Organisation", on_delete=models.PROTECT)
    nickname = models.CharField(max_length=80)

    def __str__(self) -> str:
        return str(self.id)
