"""The cold night in design/demo-data.json."""

from datetime import datetime, timedelta
from typing import Any

from django.utils.text import slugify

from modules.core import clock
from modules.core.demo import demo_id
from modules.outreach.models import ColdPlan


def seed(data: dict[str, Any]) -> None:
    night = data["cold_night"]
    organisation = demo_id("organisation", slugify(data["organisation"]))
    forecast = night["forecast_from_18_00_hourly"]
    lowest = min(forecast)
    first_hour = clock.DEMO_EVENING.replace(hour=18, minute=0)
    ColdPlan.objects.filter(organisation_id=organisation).delete()
    ColdPlan.objects.create(
        id=demo_id("cold_plan", "tonight"),
        organisation_id=organisation,
        opened_at=datetime.fromisoformat(night["opened_at"]),
        lowest_temperature=lowest,
        lowest_at=first_hour + timedelta(hours=forecast.index(lowest)),
    )
