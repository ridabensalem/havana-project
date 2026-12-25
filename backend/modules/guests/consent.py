"""What a guest can agree to share, with whom and until when. No database here."""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date

from django.db import models


class Purpose(models.TextChoices):
    BED_AND_STAY_DATES = "bed_and_stay_dates"
    FOOD_NEEDS = "food_needs_without_name"
    HEALTH_DETAILS = "health_details"


class Recipient(models.TextChoices):
    OUR_SHELTERS = "our_shelters"
    KITCHEN = "kitchen"
    PARTNER_CLINIC = "partner_clinic"


@dataclass(frozen=True)
class Option:
    purpose: Purpose
    recipient: Recipient
    # None: while the guest stays.
    months: int | None


OPTIONS = (
    Option(Purpose.BED_AND_STAY_DATES, Recipient.OUR_SHELTERS, 3),
    Option(Purpose.FOOD_NEEDS, Recipient.KITCHEN, None),
    Option(Purpose.HEALTH_DETAILS, Recipient.PARTNER_CLINIC, 1),
)
BY_PURPOSE = {option.purpose: option for option in OPTIONS}


def end_date(purpose: Purpose, today: date) -> date | None:
    """The last day. None means: while the guest stays."""
    months = BY_PURPOSE[purpose].months
    if months is None:
        return None
    years, month = divmod(today.month - 1 + months, 12)
    year, month = today.year + years, month + 1
    return date(year, month, min(today.day, monthrange(year, month)[1]))


def is_active(*, agreed: bool, ends_on: date | None, today: date, staying: bool) -> bool:
    if not agreed:
        return False
    return staying if ends_on is None else today <= ends_on
