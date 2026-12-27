"""Everything that changes the kitchen. Stock changes only by adding a line.

Changes of one item wait for each other, because the item is locked first.
"""

from collections.abc import Collection, Mapping, Sequence
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.db.models import Sum
from django.http import Http404
from django.utils.text import slugify

from modules.access.api import Actor, SiteName
from modules.core import clock
from modules.core.errors import ApiError
from modules.kitchen import selectors
from modules.kitchen.models import Batch, Cook, Item, MealPlan, MovementKind, StockMovement

LESS = {MovementKind.USED, MovementKind.THROWN_AWAY, MovementKind.COUNTED_WRONG}
MORE = {MovementKind.DELIVERY_NOT_RECORDED, MovementKind.COUNTED_WRONG}
MIXED_UP = ApiError("changed_meanwhile", "This changed. Look again.", status=409)


def plan_day(site: SiteName, day: date, changes: Mapping[str, Any]) -> MealPlan:
    """Only what is named changes, so two people can plan the menu and the portions."""
    if day not in [plan.date for plan in selectors.week(site)]:
        raise Http404
    MealPlan.objects.bulk_create([MealPlan(site_id=site.id, date=day)], ignore_conflicts=True)
    plan = MealPlan.objects.select_for_update().get(site_id=site.id, date=day)
    for name, value in changes.items():
        setattr(plan, name, value)
    if plan.cook != Cook.SPONSOR:
        plan.sponsor = ""
    plan.save()
    return plan


def _lock_items(site: SiteName, ids: Collection[UUID]) -> None:
    """Always in the same order, so that two people never wait for each other."""
    rows = Item.objects.select_for_update().filter(site_id=site.id, pk__in=ids).order_by("pk")
    if len(list(rows)) != len(set(ids)):
        raise Http404


def _left(batch_id: UUID) -> Decimal:
    total = StockMovement.objects.filter(batch_id=batch_id).aggregate(total=Sum("amount"))["total"]
    return total or Decimal(0)


def _own_code(item: Item) -> str:
    """M-001 for milk. Different from every other batch here, so it can be written on the box."""
    letter = next((sign for sign in item.name.upper() if sign.isalnum()), "X")
    taken = {
        code.upper()
        for code in Batch.objects.filter(site_id=item.site_id).values_list("code", flat=True)
    }
    number = 1
    while f"{letter}-{number:03}" in taken:
        number += 1
    return f"{letter}-{number:03}"


def _item(site: SiteName, item_id: UUID | None, new: Mapping[str, Any] | None) -> Item:
    if item_id:
        _lock_items(site, [item_id])
        return Item.objects.get(pk=item_id)
    assert new  # noqa: S101 The serializer asks for one of the two.
    made = Item(site_id=site.id, **new)
    # Two people who add the same item: the database keeps one, and the other hears about it.
    Item.objects.bulk_create([made], ignore_conflicts=True)
    if not Item.objects.filter(pk=made.pk).exists():
        raise ApiError("item_exists", "This item is on the list already.", status=409)
    return made


def deliver(actor: Actor, site: SiteName, body: Mapping[str, Any]) -> StockMovement:
    item = _item(site, body.get("item"), body.get("new_item"))
    code, use_by = body["code"], body["use_by"]
    batch = Batch.objects.filter(item=item, code__iexact=code).first() if code else None
    if batch is None:
        batch = Batch.objects.create(
            site_id=site.id, item=item, code=code or _own_code(item), use_by=use_by
        )
    elif batch.use_by != use_by:
        raise ApiError(
            "batch_has_other_date",
            "This batch has another use-by date.",
            status=409,
            details={"use_by": batch.use_by and batch.use_by.isoformat()},
        )
    return StockMovement.objects.create(
        site_id=site.id,
        batch=batch,
        kind=MovementKind.DELIVERY,
        amount=body["amount"],
        at=clock.now(),
        staff_id=actor.staff_id,
        came_from=body["came_from"],
    )


def put_on_shelf(actor: Actor, site: SiteName, code: str, amount: int) -> None:
    """A gift of something this shelter counts, so that we stop asking for it.

    Food is not counted here. It needs a use-by date, and the kitchen writes that down.
    """
    items = Item.objects.filter(site_id=site.id).exclude(public_place=None)
    item = next((row for row in items if slugify(row.name) == code), None)
    if item is None or item.batches.exclude(use_by=None).exists() or not item.batches.exists():
        return
    form = {"item": item.pk, "code": "", "use_by": None, "amount": amount, "came_from": ""}
    deliver(actor, site, form)


def take_back(actor: Actor, site_ids: Collection[str], delivery_id: UUID) -> None:
    """A wrong delivery gets a line that cancels it. Doing it twice changes nothing."""
    delivery = (
        StockMovement.objects.select_related("batch")
        .filter(pk=delivery_id, kind=MovementKind.DELIVERY, site_id__in=site_ids)
        .first()
    )
    if delivery is None:
        raise Http404
    list(Item.objects.select_for_update().filter(pk=delivery.batch.item_id))
    if StockMovement.objects.filter(undoes=delivery).exists():
        return
    if _left(delivery.batch_id) < delivery.amount:
        raise ApiError("already_used", "Some of it is used already.", status=409)
    StockMovement.objects.create(
        site_id=delivery.site_id,
        batch=delivery.batch,
        kind=MovementKind.TAKEN_BACK,
        amount=-delivery.amount,
        at=clock.now(),
        staff_id=actor.staff_id,
        undoes=delivery,
    )


def count(actor: Actor, site: SiteName, counts: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    """Add a line for each difference between the shelf and the book."""
    ids = [entry["batch"] for entry in counts]
    batches = {batch.pk: batch for batch in Batch.objects.filter(site_id=site.id, pk__in=ids)}
    if len(batches) != len(ids):
        raise Http404
    _lock_items(site, {batch.item_id for batch in batches.values()})
    changed = 0
    for entry in counts:
        before = _left(entry["batch"])
        if before != entry["expected"]:
            raise MIXED_UP
        difference = entry["counted"] - before
        if not difference:
            continue
        if entry.get("reason") not in (LESS if difference < 0 else MORE):
            raise ApiError("reason_needed", "Say what happened.")
        StockMovement.objects.create(
            site_id=site.id,
            batch=batches[entry["batch"]],
            kind=entry["reason"],
            amount=difference,
            at=clock.now(),
            staff_id=actor.staff_id,
        )
        changed += 1
    return {"counted": len(counts), "changed": changed}
