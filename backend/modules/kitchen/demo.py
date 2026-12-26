"""The kitchen in design/demo-data.json."""

from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from modules.core import clock
from modules.core.demo import demo_id
from modules.kitchen.models import Batch, Cook, Item, MealPlan, MovementKind, StockMovement, Unit

# How much we use each day, and what arrived when. The design shows only the result.
USE = {
    "Milk": "4",
    "Red lentils": "2",
    "Bread": "9",
    "Rice": "3.5",
    "Tinned tomatoes": "7",
    "Blankets": "10",
}
# The public site asks for these, in this order, until the shelf is full.
FULL = {"Blankets": (1, 31), "Red lentils": (2, 24), "Milk": (3, 46)}
ARRIVED = {
    "Milk": ("2026-12-23T09:20:00Z", 20),
    "Red lentils": ("2026-12-10T10:00:00Z", 12),
    "Bread": ("2026-12-25T15:10:00Z", 18),
    "Rice": ("2026-12-23T09:07:00Z", 42),
    "Tinned tomatoes": ("2026-12-10T10:05:00Z", 80),
    "Blankets": ("2026-12-10T10:10:00Z", 40),
}


def _sites(data: dict[str, Any]) -> list[Any]:
    return [demo_id("site", site["slug"]) for site in data["sites"]]


def clear(data: dict[str, Any]) -> None:
    sites = _sites(data)
    lines = StockMovement.objects.filter(site_id__in=sites)
    lines.exclude(undoes=None).delete()
    lines.delete()
    for model in (Batch, Item, MealPlan):
        model._default_manager.filter(site_id__in=sites).delete()


def _socks(staff: Any) -> None:
    """The public design asks for socks, and the kitchen of Harbour Street has none."""
    site = demo_id("site", "linden-house")
    item = Item.objects.create(
        id=demo_id("item", "Warm socks"),
        site_id=site,
        name="Warm socks",
        unit=Unit.PAIRS,
        daily_use=Decimal(10),
        public_place=4,
        full_stock=72,
    )
    batch = Batch.objects.create(
        id=demo_id("batch", "W-001"), site_id=site, item=item, code="W-001"
    )
    StockMovement.objects.create(
        id=demo_id("stock line", "Warm socks"),
        site_id=site,
        batch=batch,
        kind=MovementKind.DELIVERY,
        amount=12,
        at=datetime.fromisoformat("2026-12-10T10:15:00Z"),
        staff_id=staff,
    )


def seed(data: dict[str, Any]) -> None:
    kitchen = data["kitchen"]
    site = demo_id("site", "harbour-street")
    staff = demo_id("staff", "tomas")

    def line(name: str, batch: Batch, kind: MovementKind, amount: Any, at: str, **more: Any) -> Any:
        return StockMovement.objects.create(
            id=demo_id("stock line", name),
            site_id=site,
            batch=batch,
            kind=kind,
            amount=amount,
            at=datetime.fromisoformat(at),
            staff_id=staff,
            **more,
        )

    for row in kitchen["stock"]:
        name = row["item"]
        number, _, unit = row["in_stock"].partition(" ")
        item = Item.objects.create(
            id=demo_id("item", name),
            site_id=site,
            name=name,
            unit=unit or Unit.PIECES,
            daily_use=Decimal(USE[name]),
            public_place=FULL.get(name, (None, None))[0],
            full_stock=FULL.get(name, (None, None))[1],
        )
        batch = Batch.objects.create(
            id=demo_id("batch", row["batch"]),
            site_id=site,
            item=item,
            code=row["batch"],
            use_by=row["use_by"] and date.fromisoformat(row["use_by"]),
        )
        at, came = ARRIVED[name]
        came_from = "Corner bakery" if name == "Bread" else ""
        line(name, batch, MovementKind.DELIVERY, came, at, came_from=came_from)
        if used := came - int(number):
            line(f"{name} used", batch, MovementKind.USED, -used, "2026-12-25T17:00:00Z")
        if name == "Rice":
            wrong = line("typo", batch, MovementKind.DELIVERY, 420, "2026-12-23T09:05:00Z")
            line(
                "typo taken back",
                batch,
                MovementKind.TAKEN_BACK,
                -420,
                "2026-12-23T09:06:00Z",
                undoes=wrong,
            )

    _socks(staff)

    # What was cooked on top of one portion for each guest, from 18 to 24 December.
    spare = {"harbour-street": [8] * 7, "linden-house": [1, 2, 2, 1, 2, 2, 2]}
    MealPlan.objects.bulk_create(
        MealPlan(
            id=demo_id("dinner", f"{slug}/{day}"),
            site_id=demo_id("site", slug),
            date=date(2026, 12, day),
            cook=Cook.OUR_KITCHEN,
            spare=number,
        )
        for slug, numbers in spare.items()
        for day, number in enumerate(numbers, start=18)
    )

    for day in kitchen["week"]:
        cook, name = Cook.SPONSOR, day["cook"] or ""
        if name in ("", "Our kitchen"):
            cook, name = (Cook.OUR_KITCHEN if name else Cook.NOBODY), ""
        when = date.fromisoformat(day["date"])
        MealPlan.objects.create(
            id=demo_id("dinner", day["date"]),
            site_id=site,
            date=when,
            cook=cook,
            sponsor=name,
            menu=day["menu"] or "",
            dinner_at=time.fromisoformat(kitchen["dinner"]["at"]),
            spare=kitchen["dinner"]["spare"] if when == clock.DEMO_EVENING.date() else 0,
        )
