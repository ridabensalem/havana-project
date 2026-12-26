"""Rooms, beds, allocations and the waiting list.

The only file of this module that other modules may import.
"""

from modules.beds.selectors import Stay, Tonight, stays_at, tonight

__all__ = ["Stay", "Tonight", "stays_at", "tonight"]
