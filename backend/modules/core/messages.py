"""Messages to staff, by email and SMS, behind one small adapter.

Only the test service exists: it remembers what it would send, and nothing leaves the system.
A real one needs the same method and a place in SERVICES.
"""

import logging
from collections.abc import Callable
from typing import Protocol
from uuid import UUID

from django.conf import settings

log = logging.getLogger(__name__)


class Messages(Protocol):
    def send(self, channel: str, staff_id: UUID, kind: str) -> None: ...


class TestMessages:
    """Without names, numbers or addresses, because this ends up in logs."""

    __test__ = False  # Not a test, whatever pytest thinks of its name.

    def __init__(self) -> None:
        self.sent: list[tuple[UUID, str]] = []

    def send(self, channel: str, staff_id: UUID, kind: str) -> None:
        self.sent = [*self.sent[-999:], (staff_id, kind)]
        log.info("Test mode: %s about %s is not sent.", channel, kind)


_test = TestMessages()
SERVICES: dict[str, Callable[[], Messages]] = {"test": lambda: _test}


def service() -> Messages:
    return SERVICES[settings.MESSAGE_SERVICE]()
