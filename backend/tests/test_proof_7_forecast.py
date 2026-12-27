"""Proof 7. The model is used only if it is closer than "same night last week".

The numbers in docs/results.md come from here: pytest -s -k proof_7
"""

from dataclasses import dataclass
from random import Random
from statistics import fmean

import pytest

from modules.reports.forecast import AHEAD, ENOUGH, predict, same_night
from tests.winters import SEEN, UNSEEN, nights

ORIGINS = (90, 97, 104, 111)


@dataclass
class Score:
    ours: float
    same_night: float
    in_range: float
    width: float
    used_model: float


def score(seeds, make=nights) -> Score:
    ours, simple, inside, width, used = [], [], [], [], []
    for seed in seeds:
        series = make(seed)
        for known in ORIGINS:
            past, comes = series[known - 90 : known], series[known : known + AHEAD]
            found = predict(past)
            used.append(found.uses_model)
            ours += [abs(one.likely - came) for one, came in zip(found.nights, comes, strict=True)]
            simple += [abs(one - came) for one, came in zip(same_night(past), comes, strict=True)]
            inside += [
                one.low <= came <= one.high for one, came in zip(found.nights, comes, strict=True)
            ]
            width += [one.high - one.low for one in found.nights]
    return Score(*(fmean(row) for row in (ours, simple, inside, width, used)))


def test_closer_than_the_same_night_last_week_on_unseen_shelters():
    for name, seeds in (("seen", SEEN), ("unseen", UNSEEN)):
        found = score(seeds)
        print(
            f"\n{name}: wrong by {found.ours:.2f} people, "
            f"same night last week {found.same_night:.2f}, "
            f"in the range {found.in_range:.0%} (width {found.width:.1f}), "
            f"model used {found.used_model:.0%}"
        )
    assert found.ours < found.same_night
    assert 0.7 <= found.in_range <= 0.9, "8 of 10 nights should lie in the range"


@pytest.mark.parametrize("seed", range(40))
def test_the_model_is_used_only_where_it_was_closer(seed):
    found = predict(nights(seed)[:90])
    assert found.uses_model == (found.model_error < found.same_night_error)


def test_where_every_week_is_the_same_the_simple_way_wins():
    week = [20, 35, 22, 40, 21, 30, 12]
    found = predict(week * 13)
    assert found.uses_model is False
    assert found.same_night_error == 0
    assert [night.likely for night in found.nights] == week
    assert all(night.low == night.likely == night.high for night in found.nights)


def test_where_nights_have_nothing_to_do_with_each_other_the_model_wins():
    random = Random(1)  # noqa: S311
    found = predict([random.randint(20, 40) for _ in range(90)])
    assert found.uses_model is True


def test_too_few_nights_give_no_forecast():
    assert predict([20] * (ENOUGH - 1)) is None
    assert predict([20] * ENOUGH) is not None


def test_a_range_never_goes_below_nobody_and_holds_the_likely_number():
    for seed in range(20):
        small = [night // 10 for night in nights(seed)[:90]]
        for night in predict(small).nights:
            assert 0 <= night.low <= night.likely <= night.high


def test_tonight_is_never_fewer_than_who_is_here_already():
    first, second, *_ = predict([20, 22, 21] * 30, 28).nights
    assert (first.low, first.likely, first.high) == (28, 28, 28)
    assert second.likely < 28
