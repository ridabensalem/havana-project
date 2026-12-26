import secrets
from datetime import timedelta

from django.db import connection
from django.http import Http404

from modules.core import clock
from modules.core.errors import ApiError
from modules.donations import selectors
from modules.donations.models import Pledge

LASTS = timedelta(days=7)
# Without letters and digits that look or sound alike.
SIGNS = "3479ACDEFHJKMNPQRTUVWXY"


def _code() -> str:
    while True:
        code = "P-" + "".join(secrets.choice(SIGNS) for _ in range(4))
        if not Pledge.objects.filter(code=code).exists():
            return code


def promise(need: str, amount: int, key: str) -> Pledge:
    if not 0 < len(key) <= 100:
        raise ApiError("key_needed", "Send an Idempotency-Key header of up to 100 characters.")
    with connection.cursor() as cursor:
        # Promises for the same thing wait for each other, so they never pass what is needed.
        cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", [f"pledge {need}"])
    before = Pledge.objects.filter(request_key=key).first()
    if before:
        return before
    found = next((row for row in selectors.needs() if row.code == need), None)
    if found is None:
        raise Http404
    left = found.needed - found.promised
    if left <= 0:
        raise ApiError("all_promised", "Others promised everything already.", status=409)
    if amount > left:
        raise ApiError("too_many", "This is more than we need.", status=409, details={"left": left})
    now = clock.now()
    return Pledge.objects.create(
        code=_code(),
        need=need,
        amount=amount,
        created_at=now,
        until=now.date() + LASTS,
        request_key=key,
    )
