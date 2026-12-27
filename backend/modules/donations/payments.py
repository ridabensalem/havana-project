"""Payments, behind one small adapter. Only the test service exists, and it moves no money.

A real payment company sends the visitor to its own page, and tells us later that the payment
arrived. So a service answers with a page to go to, or with a payment that is finished. Only a
finished payment makes a receipt. A real service also needs an address where the company reports
payments. That address checks the company's signature and calls `services.paid`.
"""

import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from django.conf import settings


@dataclass(frozen=True)
class Checkout:
    ref: str
    # Where the visitor pays. Empty if there is nothing left to do.
    page: str
    paid: bool


class Payments(Protocol):
    def start(self, cents: int, key: str) -> Checkout: ...


class TestPayments:
    """Every payment works at once."""

    __test__ = False

    def start(self, cents: int, key: str) -> Checkout:
        return Checkout(f"test-{hashlib.sha256(key.encode()).hexdigest()}", page="", paid=True)


SERVICES: dict[str, Callable[[], Payments]] = {"test": TestPayments}


def service() -> Payments:
    return SERVICES[settings.PAYMENT_SERVICE]()
