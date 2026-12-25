from datetime import date

import pytest

from modules.guests.consent import OPTIONS, Purpose, end_date, is_active

DAY = date(2026, 12, 25)


@pytest.mark.parametrize(
    ("purpose", "today", "ends"),
    [
        (Purpose.BED_AND_STAY_DATES, DAY, date(2027, 3, 25)),
        (Purpose.HEALTH_DETAILS, DAY, date(2027, 1, 25)),
        (Purpose.FOOD_NEEDS, DAY, None),
        # A short month: the last day, never a day in the month after.
        (Purpose.HEALTH_DETAILS, date(2027, 1, 31), date(2027, 2, 28)),
        (Purpose.HEALTH_DETAILS, date(2028, 1, 31), date(2028, 2, 29)),
        (Purpose.BED_AND_STAY_DATES, date(2026, 11, 30), date(2027, 2, 28)),
    ],
)
def test_end_date(purpose, today, ends):
    assert end_date(purpose, today) == ends


@pytest.mark.parametrize(
    ("agreed", "ends_on", "staying", "active"),
    [
        (True, date(2026, 12, 26), False, True),
        (True, DAY, False, True),
        (True, date(2026, 12, 24), True, False),
        (False, date(2026, 12, 26), True, False),
        # Without a date it lasts while the guest stays.
        (True, None, True, True),
        (True, None, False, False),
        (False, None, True, False),
    ],
)
def test_is_active(agreed, ends_on, staying, active):
    assert is_active(agreed=agreed, ends_on=ends_on, today=DAY, staying=staying) is active


def test_every_consent_says_what_with_whom_and_until_when():
    assert [(o.purpose, o.recipient) for o in OPTIONS] == [
        ("bed_and_stay_dates", "our_shelters"),
        ("food_needs_without_name", "kitchen"),
        ("health_details", "partner_clinic"),
    ]
