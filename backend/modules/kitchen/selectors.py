"""What the kitchen sees. Numbers about guests, and never who they are."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from math import ceil
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from django.db.models import Q, QuerySet, Sum
from django.utils.text import slugify

from modules.access.api import SiteName, staff_names
from modules.beds import api as beds
from modules.core import clock, rls
from modules.guests import api as guests
from modules.kitchen.models import Batch, Item, MealPlan, MovementKind, StockMovement
from modules.kitchen.stock import StockStatus, status
from modules.outreach import api as outreach

WEEK = 7
# With fewer guests, a number could show who has a need. See docs/decisions/0010.
ENOUGH_GUESTS_FOR_NUMBERS = 10
DELIVERIES_OF_DAYS = 7
DELIVERIES_AT_MOST = 200
ORDER = (
    StockStatus.PAST_DATE,
    StockStatus.RUNNING_LOW,
    StockStatus.USE_FIRST,
    StockStatus.ENOUGH,
)


def today(site: SiteName) -> date:
    return clock.now().astimezone(ZoneInfo(site.timezone)).date()


def _tonight(site: SiteName) -> tuple[beds.Tonight, dict[str, int]]:
    """The system counts. The kitchen could not read these rows, and must not."""
    with rls.system():
        tonight = beds.tonight(site.id)
        return tonight, guests.count_food_needs(tonight.guest_ids)


def _food_needs(tonight: beds.Tonight, counts: dict[str, int]) -> dict[str, Any]:
    if tonight.guests_in + tonight.expected < ENOUGH_GUESTS_FOR_NUMBERS:
        return {"few_guests": True, "counts": None}
    most_first = sorted(counts.items(), key=lambda item: -item[1])
    rows = [{"need": need, "guests": number} for need, number in most_first if number]
    return {"few_guests": False, "counts": rows}


def spare_portions(site_id: str, first: date, last: date) -> dict[date, int]:
    """What was cooked on top of one portion for each guest."""
    plans = MealPlan.objects.filter(site_id=site_id, date__range=(first, last))
    return dict(plans.values_list("date", "spare"))


def amounts(site_id: str) -> QuerySet[Batch, tuple[UUID, Decimal, Decimal | None]]:
    """How much is left of each batch, and how much of it was ever delivered."""
    delivered = Q(movements__kind__in=(MovementKind.DELIVERY, MovementKind.TAKEN_BACK))
    return (
        Batch.objects.filter(site_id=site_id)
        .annotate(left=Sum("movements__amount"), came=Sum("movements__amount", filter=delivered))
        .values_list("pk", "left", "came")
    )


@dataclass(frozen=True)
class _Left:
    batch: Batch
    amount: Decimal


def _stock(site: SiteName) -> list[dict[str, Any]]:
    """Every batch with something left. An item without any keeps its newest batch on the list."""
    now_day = today(site)
    sums = {pk: (left, came) for pk, left, came in amounts(site.id)}
    by_item: dict[UUID, list[_Left]] = defaultdict(list)
    for batch in Batch.objects.filter(pk__in=sums).select_related("item").order_by("code"):
        left, came = sums[batch.pk]
        if left > 0 or came:
            by_item[batch.item_id].append(_Left(batch, left))
    rows = []
    for found in by_item.values():
        item = found[0].batch.item
        usable = sum(
            (
                entry.amount
                for entry in found
                if entry.batch.use_by is None or entry.batch.use_by >= now_day
            ),
            Decimal(0),
        )
        shown = [entry for entry in found if entry.amount > 0]
        if not shown:
            shown = [max(found, key=lambda entry: entry.batch.use_by or date.max)]
        for entry in shown:
            days, state = status(
                use_by=entry.batch.use_by if entry.amount > 0 else None,
                usable=usable,
                daily_use=item.daily_use,
                today=now_day,
            )
            rows.append(
                {
                    "batch": entry.batch.pk,
                    "item": item.name,
                    "code": entry.batch.code,
                    "use_by": entry.batch.use_by,
                    "amount": entry.amount,
                    "unit": item.unit,
                    "days": days,
                    "status": state,
                }
            )
    rows.sort(
        key=lambda row: (
            row["use_by"] is None,
            ORDER.index(row["status"]),
            row["use_by"] or date.max,
            row["item"],
        )
    )
    return rows


@dataclass(frozen=True)
class Wanted:
    """Something that runs low, for the public site. It does not say in which shelter."""

    code: str
    name: str
    unit: str
    missing: int


@dataclass(frozen=True)
class PublicItem:
    name: str
    unit: str


def public_items() -> dict[str, PublicItem]:
    """Things that the public site may ask for. Only the system may ask this."""
    rows = Item.objects.exclude(public_place=None).order_by("name", "pk")
    return {slugify(item.name): PublicItem(item.name, item.unit) for item in rows}


def wanted() -> list[Wanted]:
    """What to ask the public for, added up over all shelters. Only the system may ask this."""
    found: dict[str, Wanted] = {}
    items = Item.objects.exclude(public_place=None).exclude(full_stock=None)
    for item in items.select_related("site").order_by("public_place", "name", "pk"):
        now_day = clock.now().astimezone(ZoneInfo(item.site.timezone)).date()
        good = Q(batch__use_by=None) | Q(batch__use_by__gte=now_day)
        lines = StockMovement.objects.filter(good, batch__item=item)
        usable = lines.aggregate(total=Sum("amount"))["total"] or Decimal(0)
        _, state = status(use_by=None, usable=usable, daily_use=item.daily_use, today=now_day)
        assert item.full_stock is not None  # noqa: S101 The query above leaves those out.
        missing = ceil(item.full_stock - usable)
        if state != StockStatus.RUNNING_LOW or missing <= 0:
            continue
        code = slugify(item.name)
        before = found.get(code)
        found[code] = Wanted(
            code, item.name, item.unit, missing + (before.missing if before else 0)
        )
    return list(found.values())


def _day(plan: MealPlan) -> dict[str, Any]:
    return {
        "date": plan.date,
        "cook": plan.cook,
        "sponsor": plan.sponsor,
        "menu": plan.menu,
        "dinner_at": plan.dinner_at,
    }


def week(site: SiteName) -> list[MealPlan]:
    first = today(site)
    days = [first + timedelta(days=n) for n in range(WEEK)]
    known = {plan.date: plan for plan in MealPlan.objects.filter(site_id=site.id, date__in=days)}
    return [known.get(day) or MealPlan(site_id=site.id, date=day) for day in days]


def kitchen(site: SiteName) -> dict[str, Any]:
    tonight, counts = _tonight(site)
    plans = week(site)
    dinner = plans[0]
    return {
        "site": {"slug": site.slug, "name": site.name, "timezone": site.timezone},
        "now": clock.now(),
        "today": dinner.date,
        "dinner": {
            "at": dinner.dinner_at,
            "guests_in": tonight.guests_in,
            "expected": tonight.expected,
            "spare": dinner.spare,
            "portions": tonight.guests_in + tonight.expected + dinner.spare,
            "cold_night": outreach.cold_plan_is_open(site.organisation_id),
        },
        "food_needs": _food_needs(tonight, counts),
        "stock": _stock(site),
        "items": Item.objects.filter(site_id=site.id).order_by("name"),
        "week": [_day(plan) for plan in plans],
    }


def _delivery(row: StockMovement, names: dict[UUID, str]) -> dict[str, Any]:
    undone = getattr(row, "undone_by", None)
    return {
        "id": row.pk,
        "item": row.batch.item.name,
        "unit": row.batch.item.unit,
        "amount": row.amount,
        "code": row.batch.code,
        "use_by": row.batch.use_by,
        "from": row.came_from,
        "by": names[row.staff_id].split()[0],
        "at": row.at,
        "taken_back_at": undone and undone.at,
    }


def deliveries(site: SiteName, *, all_of_them: bool) -> dict[str, Any]:
    """The last week, or everything if there is nothing in it. `older` says if there is more."""
    zone = ZoneInfo(site.timezone)
    first = datetime.combine(today(site) - timedelta(days=DELIVERIES_OF_DAYS - 1), time(), zone)
    rows = (
        StockMovement.objects.filter(site_id=site.id, kind=MovementKind.DELIVERY)
        .select_related("batch__item", "undone_by")
        .order_by("-at", "-id")
    )
    shown = list(rows.filter(at__gte=first)[:DELIVERIES_AT_MOST]) if not all_of_them else []
    older = bool(shown) and rows.filter(at__lt=shown[-1].at).exists()
    if not shown:
        shown = list(rows[:DELIVERIES_AT_MOST])
    names = staff_names({row.staff_id for row in shown})
    return {
        "site": {"slug": site.slug, "name": site.name, "timezone": site.timezone},
        "now": clock.now(),
        "deliveries": [_delivery(row, names) for row in shown],
        "older": older,
    }
