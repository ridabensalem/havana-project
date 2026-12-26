"""Rooms, beds, allocations and the waiting list.

The only file of this module that other modules may import.
"""

from modules.beds.asking import (
    BedNews,
    ask_for_bed,
    last_bed,
    news_about,
    refuse,
    stop_asking,
    who_waits,
)
from modules.beds.forgetting import (
    Found,
    asked_since,
    find_here,
    forget,
    last_nights,
    sleeps_somewhere,
    stays_of,
)
from modules.beds.nights import Night, last_night, nights
from modules.beds.selectors import BED_ROLES, Stay, Tonight, stays_at, tonight, who_has_a_bed
from modules.beds.shelters import count_beds

__all__ = [
    "BED_ROLES",
    "BedNews",
    "Found",
    "Night",
    "Stay",
    "Tonight",
    "ask_for_bed",
    "asked_since",
    "count_beds",
    "find_here",
    "forget",
    "last_bed",
    "last_night",
    "last_nights",
    "news_about",
    "nights",
    "refuse",
    "sleeps_somewhere",
    "stays_at",
    "stays_of",
    "stop_asking",
    "tonight",
    "who_has_a_bed",
    "who_waits",
]
