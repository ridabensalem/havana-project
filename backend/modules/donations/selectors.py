from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import F, Sum
from django.db.models.functions import Coalesce
from django.http import Http404

from modules.access.api import SiteName, organisation_by_slug, organisations
from modules.core import clock, rls
from modules.core.errors import ApiError
from modules.donations.models import Pledge, Receipt
from modules.kitchen import api as kitchen


@dataclass(frozen=True)
class Need:
    code: str
    name: str
    unit: str
    needed: int
    promised: int


def needs() -> list[Need]:
    """What runs low in all shelters together, and what others promised to bring."""
    today = clock.now().date()
    promised = dict(
        Pledge.objects.filter(until__gt=today, delivered_at=None)
        .values_list("need")
        .annotate(total=Sum("amount"))
        .order_by()
    )
    return [
        Need(row.code, row.name, row.unit, row.missing, promised.get(row.code, 0))
        for row in kitchen.wanted()
    ]


def today(organisation_id: UUID | str) -> date:
    sites = organisations()[str(organisation_id)]
    zone = sites[0].timezone if sites else "UTC"
    return clock.now().astimezone(ZoneInfo(zone)).date()


def public_organisation() -> tuple[UUID, date]:
    """Who gets the money that visitors give, and which day it is there."""
    found = organisation_by_slug(settings.GIFTS_GO_TO)
    if found is None:
        raise ApiError("no_gifts_now", "We cannot take gifts at the moment.", status=503)
    return found, today(found)


def gifts_left(organisation_id: UUID | str) -> list[tuple[str, int]]:
    """Every gift of money that is not used up, with its cents. The oldest first."""
    gifts = Receipt.objects.filter(organisation_id=organisation_id).exclude(cents=None)
    left = gifts.annotate(left=F("cents") - Coalesce(Sum("shares__cents"), 0))
    return list(left.filter(left__gt=0).order_by("made_at", "number").values_list("number", "left"))


def _paid_for(found: Receipt) -> list[dict[str, Any]]:
    shares = found.shares.select_related("purchase")
    return [
        {
            "what": share.purchase.what,
            "cents": share.cents,
            # Otherwise other gifts paid the rest.
            "whole": share.cents == share.purchase.cents,
        }
        for share in shares.order_by("purchase__bought_on", "-purchase__cents", "pk")
    ]


def receipt(number: str) -> dict[str, Any]:
    found = Receipt.objects.filter(number=number.strip().upper()).first()
    if found is None:
        raise Http404
    paid_for = _paid_for(found)
    return {
        "number": found.number,
        "cents": found.cents,
        "goods": _goods(found),
        "given_on": found.given_on,
        "paid_for": paid_for,
        "unused_cents": (found.cents or 0) - sum(part["cents"] for part in paid_for),
        "dinners": found.dinners,
    }


def _goods(found: Receipt) -> dict[str, Any] | None:
    if found.cents is not None:
        return None
    return {"what": found.what, "amount": found.amount, "unit": found.unit}


LAST_GIFTS = 20


def overview(site: SiteName) -> dict[str, Any]:
    """For the manager. Gifts belong to the whole organisation."""
    with rls.system():
        day = today(site.organisation_id)
        names = kitchen.public_items()
        pledges = list(
            Pledge.objects.filter(until__gt=day, delivered_at=None).order_by("until", "created_at")
        )
    gifts = Receipt.objects.filter(organisation_id=site.organisation_id)
    this_month = gifts.filter(given_on__year=day.year, given_on__month=day.month)
    last = gifts.annotate(used=Coalesce(Sum("shares__cents"), 0))
    rows = list(last.order_by("-made_at", "-number")[:LAST_GIFTS])
    with rls.system():
        ids = [row.pledge_id for row in rows if row.pledge_id]
        codes = dict(Pledge.objects.filter(pk__in=ids).values_list("pk", "code"))
    return {
        "site": site,
        "now": clock.now(),
        "today": day,
        "unused_cents": sum(left for _, left in gifts_left(site.organisation_id)),
        "month_cents": this_month.aggregate(total=Sum("cents"))["total"] or 0,
        "promised": [
            {
                "code": pledge.code,
                "what": names[pledge.need].name if pledge.need in names else pledge.need,
                "unit": names[pledge.need].unit if pledge.need in names else kitchen.Unit.PIECES,
                "amount": pledge.amount,
                "until": pledge.until,
            }
            for pledge in pledges
        ],
        "gifts": [
            {
                "number": row.number,
                "cents": row.cents,
                "goods": _goods(row),
                "given_on": row.given_on,
                "used_cents": row.used,
                "promise": codes[row.pledge_id] if row.pledge_id else "",
            }
            for row in rows
        ],
    }
