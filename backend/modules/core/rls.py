"""Tells PostgreSQL who is asking, so that row-level security can decide.

The values last until the block ends, and never longer than its transaction. Without them
the policies return no rows. See docs/decisions/0003-who-is-asking.md.
"""

import json
from collections.abc import Iterator, Mapping
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field

from django.db import connection, transaction

from modules.core import clock


@dataclass(frozen=True)
class Scope:
    """Where one role applies."""

    organisations: tuple[str, ...] = ()
    sites: tuple[str, ...] = ()


@dataclass(frozen=True)
class Context:
    staff_id: str = ""
    organisations: tuple[str, ...] = ()
    sites: tuple[str, ...] = ()
    roles: Mapping[str, Scope] = field(default_factory=dict)
    is_system: bool = False

    def values(self) -> dict[str, str]:
        roles = {
            role: {"organisations": scope.organisations, "sites": scope.sites}
            for role, scope in self.roles.items()
        }
        return {
            "app.staff_id": self.staff_id,
            "app.organisations": "{" + ",".join(self.organisations) + "}",
            "app.sites": "{" + ",".join(self.sites) + "}",
            "app.roles": json.dumps(roles),
            "app.now": clock.now().isoformat(),
            "app.system": "on" if self.is_system else "",
        }


NOBODY = Context()


def _set(values: Mapping[str, str]) -> None:
    calls = ", ".join(["set_config(%s, %s, true)"] * len(values))
    parameters = [text for pair in values.items() for text in pair]
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT {calls}", parameters)


def _current() -> dict[str, str]:
    names = list(NOBODY.values())
    calls = ", ".join(["COALESCE(current_setting(%s, true), '')"] * len(names))
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT {calls}", names)
        return dict(zip(names, cursor.fetchone(), strict=True))


def switch(context: Context) -> None:
    """Change who is asking inside an open `acting` block."""
    if not connection.in_atomic_block:
        raise RuntimeError("Set the context inside a transaction.")
    _set(context.values())


@contextmanager
def acting(context: Context) -> Iterator[None]:
    """Run a block in a transaction as this person, then go back to who was asking before."""
    with transaction.atomic():
        before = _current()
        _set(context.values())
        yield
        # After a rollback PostgreSQL has already put the old values back.
        if not connection.needs_rollback:
            _set(before)


def system() -> AbstractContextManager[None]:
    """For the system's own work: signing in, background jobs and demo data."""
    return acting(Context(is_system=True))
