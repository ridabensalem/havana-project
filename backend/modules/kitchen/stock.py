"""How long stock lasts and what to do about it. No database here."""

from datetime import date
from decimal import Decimal

from django.db import models

LOW_AT_DAYS = 2
USE_SOON_DAYS = 2


class StockStatus(models.TextChoices):
    PAST_DATE = "past_date"
    RUNNING_LOW = "running_low"
    USE_FIRST = "use_first"
    ENOUGH = "enough"


def status(
    *, use_by: date | None, usable: Decimal, daily_use: Decimal, today: date
) -> tuple[int | None, StockStatus]:
    """Whole days that all usable stock of the item lasts, and the status of one batch.

    None days means that nothing usable is left. "Use first" is for a batch that ends soon
    while there is more than we need until then. Otherwise we use it up in time anyway.
    """
    lasts = usable / daily_use
    days = int(lasts) if usable > 0 else None
    left = (use_by - today).days if use_by else None
    if left is not None and left < 0:
        return days, StockStatus.PAST_DATE
    if left is not None and left <= USE_SOON_DAYS and lasts > left:
        return days, StockStatus.USE_FIRST
    if days is None or days <= LOW_AT_DAYS:
        return days, StockStatus.RUNNING_LOW
    return days, StockStatus.ENOUGH
