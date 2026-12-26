"""Rooms, beds, allocations and the waiting list.

The only file of this module that other modules may import.
"""

from modules.beds.selectors import Stay, stays_at

__all__ = ["Stay", "stays_at"]
