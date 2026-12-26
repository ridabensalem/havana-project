"""Repeating a create call gives the first answer again. The app may retry safely.

Use it inside a StaffView. The key is saved in the same transaction as the work, so a refused
request leaves no key behind and may be tried again.
"""

import hashlib
import json
from collections.abc import Callable, Iterable
from datetime import timedelta
from typing import Any
from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import TextField
from django.db.models.functions import Cast
from drf_spectacular.utils import OpenApiParameter
from rest_framework.request import Request
from rest_framework.response import Response

from modules.core import clock
from modules.core.errors import ApiError
from modules.core.models import AnsweredRequest

KEEP_FOR = timedelta(days=1)

KEY_HEADER = OpenApiParameter(
    "Idempotency-Key",
    str,
    OpenApiParameter.HEADER,
    required=True,
    description="A new random value for each action. Send the same one when you try again.",
)


def forget_old() -> None:
    """Every night. An answer may name a guest, so it may not stay longer than needed."""
    AnsweredRequest.objects.filter(created_at__lt=clock.now() - KEEP_FOR).delete()


def forget_about(ids: Iterable[UUID]) -> None:
    """Saved answers that name one of these ids. Call it as the system."""
    text = AnsweredRequest.objects.annotate(text=Cast("body", TextField()))
    for item in ids:
        text.filter(text__contains=str(item)).delete()


def once(request: Request, work: Callable[[], dict[str, Any]], *, status: int = 201) -> Response:
    """Answer with what `work` returns, or with the first answer to the same request."""
    key = request.headers.get("Idempotency-Key", "")
    if not 0 < len(key) <= 100:
        raise ApiError("key_needed", "Send an Idempotency-Key header of up to 100 characters.")
    content = json.dumps([request.path, request.data], sort_keys=True, default=str)
    fingerprint = hashlib.sha256(content.encode()).hexdigest()
    staff_id = str(request.user.pk)
    mine = AnsweredRequest.objects.filter(staff_id=staff_id)
    now = clock.now()
    mine.filter(created_at__lt=now - KEEP_FOR).delete()
    try:
        with transaction.atomic():
            # The same key in another request waits here until this one is finished.
            saved = AnsweredRequest.objects.create(
                staff_id=staff_id,
                key=key,
                fingerprint=fingerprint,
                status=status,
                body={},
                created_at=now,
            )
    except IntegrityError:
        first = mine.get(key=key)
        if first.fingerprint != fingerprint:
            raise ApiError(
                "key_used_before", "This key belongs to another request.", status=409
            ) from None
        return Response(first.body, status=first.status)
    saved.body = work()
    saved.save(update_fields=["body"])
    return Response(saved.body, status=saved.status)
