"""The promises in design/demo-data.json, and what the example receipt paid for."""

from datetime import date
from typing import Any

from django.utils.text import slugify

from modules.core import clock
from modules.donations.models import Pledge, Receipt
from modules.donations.services import LASTS


def seed(data: dict[str, Any]) -> None:
    Pledge.objects.all().delete()
    Receipt.objects.all().delete()
    for n, row in enumerate(data["public"]["needs"]):
        Pledge.objects.create(
            code=f"P-DEM{n}",
            need=slugify(row["item"]),
            amount=row["promised"],
            created_at=clock.DEMO_EVENING,
            until=clock.now().date() + LASTS,
            request_key=f"demo {n}",
        )
    Receipt.objects.create(
        number=data["public"]["receipt_example"],
        euros=60,
        given_on=date(2026, 12, 12),
        paid_for=[
            {"what": "20 kg of red lentils", "euros": 38},
            {"what": "20 litres of milk", "euros": 22},
        ],
        dinners=90,
    )
