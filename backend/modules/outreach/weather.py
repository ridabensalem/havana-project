"""The forecast, behind one small adapter. Only an invented one exists."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol
from zoneinfo import ZoneInfo

from django.conf import settings

from modules.core import clock

# The night in design/demo-data.json. The hours of the day around it are made up too.
NIGHT = (-3, -4, -5, -5.4, -5.8, -6.2, -6.5, -6.8, -7, -6.8, -6.5, -6.1, -5.6, -4.8, -3.4, -1.8)
DAY = (-0.5, 0.4, 0.9, 1, 0.6, 0, -1, -2.1)
CURVE = dict(enumerate((*NIGHT, *DAY), start=18))
HOURS = 48


class NoForecastError(Exception):
    """The service did not answer. The plan stays as it is."""


@dataclass(frozen=True)
class Reading:
    at: datetime
    temperature: float


class Weather(Protocol):
    def readings(self, timezone: str) -> list[Reading]: ...


class TestWeather:
    """Every night is the cold night of the demo."""

    __test__ = False

    def readings(self, timezone: str) -> list[Reading]:
        here = clock.now().astimezone(ZoneInfo(timezone))
        first = here.replace(minute=0, second=0, microsecond=0) - timedelta(hours=24)
        hours = [first + timedelta(hours=number) for number in range(HOURS + 24)]
        return [Reading(at, CURVE[at.hour if at.hour >= 18 else at.hour + 24]) for at in hours]


SERVICES: dict[str, Callable[[], Weather]] = {"test": TestWeather}


def service() -> Weather:
    return SERVICES[settings.WEATHER_SERVICE]()
