from typing import Any

from django.utils.text import slugify

from modules.core.demo import demo_id
from modules.records.models import KeepingRules


def seed(data: dict[str, Any]) -> None:
    ours = demo_id("organisation", slugify(data["organisation"]))
    KeepingRules.objects.filter(organisation_id=ours).delete()
