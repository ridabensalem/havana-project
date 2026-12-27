"""Who is offered a free bed first. A plain function. Nothing is held until staff do it."""

from collections.abc import Hashable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime

ORDER = ("at_door", "outreach", "waiting_list")
NEVER = datetime.max.replace(tzinfo=UTC)


@dataclass(frozen=True)
class Waiter:
    who: Hashable
    # Kinds of room. Empty means that nobody has asked, so staff see them for every bed.
    fits: frozenset[str]
    step_free: bool = False
    source: str = ""
    since: datetime | None = None
    # Rooms where someone sleeps from whom they are kept apart.
    apart_from: frozenset[str] = frozenset()


def offer(room: str, kind: str, waiting: Iterable[Waiter]) -> list[Waiter]:
    """Everyone who may get a bed in this room, the first offer first."""
    is_step_free = kind == "step_free"

    def suits(item: Waiter) -> bool:
        if room in item.apart_from:
            return False
        if kind == "extra":  # One hall for every single guest.
            return True
        return not item.fits or kind in item.fits or (is_step_free and item.step_free)

    def place(item: Waiter) -> tuple[bool, int, datetime]:
        source = ORDER.index(item.source) if item.source in ORDER else len(ORDER)
        # First for a step-free bed, and last for a bed that they can hardly reach.
        return item.step_free != is_step_free, source, item.since or NEVER

    return sorted((item for item in waiting if suits(item)), key=place)
