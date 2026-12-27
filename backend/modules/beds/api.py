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
from modules.beds.cold_nights import (
    ExtraBeds,
    ShelterBeds,
    Waiter,
    beds_tonight,
    close_extra_beds,
    count_extra_beds,
    expect,
    had_a_bed,
    show_extra_beds,
    waiters_at,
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
from modules.beds.nights import COUNTED_AT, Night, last_night, nights
from modules.beds.selectors import BED_ROLES, Stay, Tonight, stays_at, tonight, who_has_a_bed
from modules.beds.shelters import count_beds

__all__ = [
    "BED_ROLES",
    "COUNTED_AT",
    "BedNews",
    "ExtraBeds",
    "Found",
    "Night",
    "ShelterBeds",
    "Stay",
    "Tonight",
    "Waiter",
    "ask_for_bed",
    "asked_since",
    "beds_tonight",
    "close_extra_beds",
    "count_beds",
    "count_extra_beds",
    "expect",
    "find_here",
    "forget",
    "had_a_bed",
    "last_bed",
    "last_night",
    "last_nights",
    "news_about",
    "nights",
    "refuse",
    "show_extra_beds",
    "sleeps_somewhere",
    "stays_at",
    "stays_of",
    "stop_asking",
    "tonight",
    "waiters_at",
    "who_has_a_bed",
    "who_waits",
]
