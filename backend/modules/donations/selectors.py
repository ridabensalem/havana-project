from dataclasses import dataclass

from django.db.models import Sum
from django.http import Http404

from modules.core import clock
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
        Pledge.objects.filter(until__gt=today)
        .values_list("need")
        .annotate(total=Sum("amount"))
        .order_by()
    )
    return [
        Need(row.code, row.name, row.unit, row.missing, promised.get(row.code, 0))
        for row in kitchen.wanted()
    ]


def receipt(number: str) -> Receipt:
    found = Receipt.objects.filter(number=number.strip().upper()).first()
    if found is None:
        raise Http404
    return found
