from argparse import ArgumentParser
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from django.core.management import BaseCommand, CommandError

from modules.access.api import organisations
from modules.core import clock, live, rls
from modules.outreach.cold_night import CHANGED, zone_of
from modules.outreach.models import Gift, Team


class Command(BaseCommand):
    help = "What a team hands out tonight, and when it is back."

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("team")
        parser.add_argument("--back", help="For example 20:30", required=True)
        parser.add_argument("--gives", nargs="*", default=[], choices=Gift.values)

    def handle(self, *args: Any, **options: Any) -> None:
        with rls.system():
            team = Team.objects.filter(name=options["team"]).first()
            if team is None:
                raise CommandError("There is no team with this name.")
            sites = organisations()[str(team.organisation_id)]
            here = clock.now().astimezone(ZoneInfo(zone_of(sites)))
            try:
                back = datetime.strptime(options["back"], "%H:%M").time()  # noqa: DTZ007
            except ValueError:
                raise CommandError("Write the time like 20:30.") from None
            team.back_at = datetime.combine(here.date(), back, here.tzinfo)
            team.hands_out = options["gives"]
            team.save(update_fields=["back_at", "hands_out"])
            for site in sites:
                live.announce(CHANGED, site.id)
        self.stdout.write("Done.")
