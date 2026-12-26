from argparse import ArgumentParser
from typing import Any

from django.core.management import BaseCommand, CommandError

from modules.access.api import Role, find_staff, load_actor
from modules.core import rls
from modules.outreach.models import Team, TeamMember


class Command(BaseCommand):
    help = "Put an outreach worker in a team. The team is made if it is new."

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("email")
        parser.add_argument("team")

    def handle(self, *args: Any, **options: Any) -> None:
        user = find_staff(options["email"])
        held = load_actor(user).held if user else ()
        organisation = next(
            (item.organisation_id for item in held if item.role == Role.OUTREACH_WORKER), None
        )
        if user is None or organisation is None:
            raise CommandError("This is not the email of an outreach worker.")
        with rls.system():
            team, _ = Team.objects.get_or_create(organisation_id=organisation, name=options["team"])
            TeamMember.objects.update_or_create(staff_id=user.pk, defaults={"team": team})
        self.stdout.write("Done. The outreach app shows it at the next connection.")
