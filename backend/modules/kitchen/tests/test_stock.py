from datetime import date
from decimal import Decimal

import pytest

from modules.kitchen.stock import status

TODAY = date(2026, 12, 25)


@pytest.mark.parametrize(
    ("use_by", "usable", "daily", "days", "expected"),
    [
        # The rows of the design.
        (date(2026, 12, 27), 6, 4, 1, "running_low"),
        (date(2027, 3, 14), 4, 2, 2, "running_low"),
        (date(2026, 12, 26), 18, 9, 2, "use_first"),
        (date(2027, 8, 30), 42, "3.5", 12, "enough"),
        (None, 6, 10, 0, "running_low"),
        # Tomorrow is the last day, but it is all used by then.
        (date(2026, 12, 26), 9, 9, 1, "running_low"),
        (date(2026, 12, 25), 9, 9, 1, "use_first"),
        # Food past its date is never "use first".
        (date(2026, 12, 24), 90, 9, 10, "past_date"),
        (date(2027, 8, 30), 0, 9, None, "running_low"),
    ],
)
def test_status(use_by, usable, daily, days, expected):
    found = status(use_by=use_by, usable=Decimal(usable), daily_use=Decimal(daily), today=TODAY)
    assert found == (days, expected)
