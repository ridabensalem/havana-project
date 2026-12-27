"""How many people may need a bed on the next nights. Plain functions, numbers in and out.

Two ways to guess: the same night last week, or the last weeks together. The second is used only
where it was closer on the past nights of this shelter. The answer is a range, not one number.
See docs/decisions/0018-forecast.md.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from math import ceil, floor
from statistics import fmean

AHEAD = 7
WEEK = 7
# Newer nights count more. After so many nights one counts half.
HALF_LIFE = 10
# Weeks that a weekday needs before we believe half of what it shows.
DOUBT = 3
# The evenings from which we try both ways, and the nights that each try can look back on.
TRIES = 28
LOOKS_BACK = 21
ENOUGH = LOOKS_BACK + TRIES
# 8 of 10 nights should lie in the range.
OUTSIDE = 0.1

Guess = Callable[[Sequence[int]], list[float]]


@dataclass(frozen=True)
class Night:
    low: int
    likely: int
    high: int


@dataclass(frozen=True)
class Forecast:
    nights: list[Night]
    uses_model: bool
    # By how many people each way was wrong on average.
    model_error: float
    same_night_error: float


def same_night(past: Sequence[int]) -> list[float]:
    return [float(past[len(past) - WEEK + step]) for step in range(AHEAD)]


def last_weeks(past: Sequence[int]) -> list[float]:
    """The usual number of these weeks, plus what is usual for this day of the week."""
    end = len(past)
    # A night is compared with the week around it, so a rising number is no weekday.
    away, counted = [0.0] * WEEK, [0] * WEEK
    around = sum(past[:WEEK])
    for place in range(3, end - 3):
        day = (end - place) % WEEK
        away[day] += past[place] - around / WEEK
        counted[day] += 1
        if place + 4 < end:
            around += past[place + 4] - past[place - 3]
    usual = [away[day] / (counted[day] + DOUBT) for day in range(WEEK)]
    fades = 0.5 ** (1 / HALF_LIFE)
    total = weights = 0.0
    for place in range(end):
        total = total * fades + past[place] - usual[(end - place) % WEEK]
        weights = weights * fades + 1
    level = total / weights
    return [max(0.0, level + usual[-step % WEEK]) for step in range(AHEAD)]


def _misses(past: Sequence[int], guess: Guess) -> list[float]:
    """What came, minus what this way would have said on each of the last evenings."""
    found = []
    for known in range(len(past) - TRIES, len(past)):
        said = guess(past[:known])
        found += [came - one for came, one in zip(past[known:], said, strict=False)]
    return found


def _edge(ordered: Sequence[float], part: float) -> float:
    return ordered[min(len(ordered) - 1, int(part * len(ordered)))]


def predict(past: Sequence[int], here: int = 0) -> Forecast | None:
    """The next 7 nights after these ones, or None if the past is too short to compare.

    `here` is how many people have a bed already for the first of them.
    """
    if len(past) < ENOUGH:
        return None
    misses = {way: _misses(past, way) for way in (same_night, last_weeks)}
    errors = {way: fmean(abs(one) for one in found) for way, found in misses.items()}
    uses_model = errors[last_weeks] < errors[same_night]
    way = last_weeks if uses_model else same_night
    ordered = sorted(misses[way])
    lowest, highest = _edge(ordered, OUTSIDE), _edge(ordered, 1 - OUTSIDE)
    nights = [
        Night(
            low=max(0, floor(min(one, one + lowest))),
            likely=round(one),
            high=ceil(max(one, one + highest)),
        )
        for one in way(past)
    ]
    first = nights[0]
    nights[0] = Night(max(first.low, here), max(first.likely, here), max(first.high, here))
    return Forecast(
        nights=nights,
        uses_model=uses_model,
        model_error=errors[last_weeks],
        same_night_error=errors[same_night],
    )
