"""The promises in design/demo-data.json, a few gifts and what they paid for."""

from datetime import UTC, date, datetime
from typing import Any

from django.utils.text import slugify

from modules.core import clock
from modules.core.demo import demo_id
from modules.donations.models import Pledge, Purchase, Receipt, Share
from modules.donations.services import LASTS
from modules.kitchen.api import Unit


def seed(data: dict[str, Any]) -> None:
    Purchase.objects.all().delete()
    Receipt.objects.all().delete()
    Pledge.objects.all().delete()
    for n, row in enumerate(data["public"]["needs"]):
        Pledge.objects.create(
            code=f"P-DEM{n}",
            need=slugify(row["item"]),
            amount=row["promised"],
            created_at=clock.DEMO_EVENING,
            until=clock.now().date() + LASTS,
            request_key=f"demo {n}",
        )
    _gifts(data)


def _gifts(data: dict[str, Any]) -> None:
    ids = {
        "organisation_id": demo_id("organisation", slugify(data["organisation"])),
        "site_id": demo_id("site", "harbour-street"),
    }
    helena = demo_id("staff", "helena")
    promise = Pledge.objects.create(
        code="P-7K4M",
        need="blankets",
        amount=5,
        created_at=_at(19),
        until=date(2026, 12, 26),
        delivered_at=_at(22),
        request_key="demo brought",
    )
    first = data["public"]["receipt_example"]
    money = ((first, 6_000, 12, 90), ("HH-2049", 10_000, 19, None), ("HH-2051", 2_500, 23, None))
    for number, cents, day, dinners in money:
        Receipt.objects.create(
            number=number,
            organisation_id=ids["organisation_id"],
            cents=cents,
            payment_ref=f"demo-{number}",
            given_on=date(2026, 12, day),
            made_at=_at(day),
            dinners=dinners,
        )
    Receipt.objects.create(
        number="HH-2050",
        organisation_id=ids["organisation_id"],
        what="Blankets",
        amount=5,
        unit=Unit.PIECES,
        pledge=promise,
        given_on=date(2026, 12, 22),
        made_at=_at(22),
        received_by_id=helena,
    )
    bought = (
        ("20 kg of red lentils", 3_800, 13, first),
        ("20 litres of milk", 2_200, 13, first),
        ("12 kg of rice", 2_400, 20, "HH-2049"),
        # Other gifts paid the rest of it.
        ("12 loaves of bread", 1_200, 21, "HH-2049"),
    )
    for what, cents, day, number in bought:
        purchase = Purchase.objects.create(
            id=demo_id("purchase", what),
            **ids,
            what=what,
            cents=cents,
            bought_on=date(2026, 12, day),
            made_by_id=helena,
        )
        Share.objects.create(purchase=purchase, receipt_id=number, cents=cents)


def _at(day: int) -> datetime:
    return datetime(2026, 12, day, 11, tzinfo=UTC)
