from celery import shared_task

from modules.access.api import organisations
from modules.core import rls


@shared_task
def look_at_forecast() -> None:
    from modules.outreach.cold_night import look

    with rls.system():
        found = list(organisations())
    for organisation_id in found:
        look(organisation_id)
