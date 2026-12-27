from argparse import ArgumentParser
from typing import Any

from django.core.management import BaseCommand, CommandError

from modules.access.api import organisations
from modules.beds.models import ExtraSpace
from modules.core import rls


class Command(BaseCommand):
    help = "Where a shelter can open extra beds on a cold night, and how many fit there."

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("shelter", help="For example linden-house")
        parser.add_argument("place", help='For example "Day room"')
        parser.add_argument("at_most", type=int)

    def handle(self, *args: Any, **options: Any) -> None:
        if not 1 <= options["at_most"] <= 99:
            raise CommandError("Write a number from 1 to 99.")
        with rls.system():
            sites = {site.slug: site for found in organisations().values() for site in found}
            if options["shelter"] not in sites:
                raise CommandError("There is no shelter with this name.")
            site_id = sites[options["shelter"]].id
            space = ExtraSpace.objects.filter(site_id=site_id).first()
            if space and space.ready > options["at_most"]:
                raise CommandError("More beds than that are ready now.")
            ExtraSpace.objects.update_or_create(
                site_id=site_id,
                defaults={"place": options["place"][:60], "at_most": options["at_most"]},
            )
        self.stdout.write("Done.")
