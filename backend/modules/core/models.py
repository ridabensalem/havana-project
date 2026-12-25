import uuid
from typing import ClassVar

from django.core.serializers.json import DjangoJSONEncoder
from django.db import models


class AnsweredRequest(models.Model):
    """The answer to a create call, kept so that a repeat creates nothing new."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    staff_id = models.UUIDField()
    key = models.CharField(max_length=100)
    fingerprint = models.CharField(max_length=64)
    status = models.PositiveSmallIntegerField()
    body = models.JSONField(encoder=DjangoJSONEncoder)
    created_at = models.DateTimeField()

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["staff_id", "key"], name="one_answer_per_key")
        ]

    def __str__(self) -> str:
        return str(self.id)


class OutboxEvent(models.Model):
    """Something changed at a site. Never says what or about whom. The id is the version."""

    id = models.BigAutoField(primary_key=True)
    type = models.CharField(max_length=40)
    site_id = models.UUIDField()
    due_at = models.DateTimeField()
    published_at = models.DateTimeField(null=True)

    class Meta:
        indexes: ClassVar = [
            models.Index(
                fields=["due_at"],
                condition=models.Q(published_at__isnull=True),
                name="outbox_waiting",
            )
        ]

    def __str__(self) -> str:
        return f"{self.type} {self.pk}"
