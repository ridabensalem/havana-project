from argparse import ArgumentParser
from typing import Any
from uuid import UUID

from django.core.management import BaseCommand, CommandError
from django.db import transaction

from modules.access.api import SiteName, organisations, record
from modules.beds.models import Allocation
from modules.beds.selectors import active
from modules.core import clock, live, rls
from modules.guests import api as guests


class Command(BaseCommand):
    """Beds, not names, because what someone types here stays in the history of the shell."""

    help = "Keep two guests in different rooms. Say in which beds they sleep now."

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("shelter", help="for example harbour-street")
        parser.add_argument("bed", help="the bed of one guest, for example 1-01")
        parser.add_argument("other_bed", help="the bed of the other guest")
        parser.add_argument("--end", action="store_true", help="they may share a room again")

    def handle(self, *args: Any, **options: Any) -> None:
        with transaction.atomic():
            with rls.system():
                sites = [site for found in organisations().values() for site in found]
                site = next((item for item in sites if item.slug == options["shelter"]), None)
                if site is None:
                    raise CommandError("There is no shelter with this short name.")
                pair = [_sleeps_in(site, options[name]) for name in ("bed", "other_bed")]
            if pair[0] == pair[1]:
                raise CommandError("This is one guest or one family.")
            change = guests.end_keep_apart if options["end"] else guests.keep_apart
            change(*pair)
            for guest_id in pair:
                record(
                    "keep_apart_ended" if options["end"] else "keep_apart_set",
                    organisation_id=site.organisation_id,
                    site_id=site.id,
                    guest_id=guest_id,
                )
            with rls.system():
                live.announce("beds_changed", site.id)
        self.stdout.write("Done. The bed board and the bed suggestions follow this now.")


def _sleeps_in(site: SiteName, label: str) -> UUID:
    row = Allocation.objects.filter(
        active(clock.now()), bed__room__site_id=site.id, bed__label=label
    ).first()
    if row is None:
        raise CommandError(f"Nobody has bed {label} now.")
    if row.guest_id:
        return row.guest_id
    # What counts for one of a family counts for all of them.
    members = guests.members(row.who_id)
    if not members:
        raise CommandError(f"Nobody of the family in bed {label} is registered yet.")
    return members[0]
