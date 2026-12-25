from typing import Any

from django.conf import settings
from django.core.management import BaseCommand, CommandError

from modules.core import demo


class Command(BaseCommand):
    help = "Load the invented demo data. Works only when DEMO_MODE=1."

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEMO_MODE:
            raise CommandError("Demo data can only be loaded when DEMO_MODE=1.")
        demo.reset()
        self.stdout.write("The demo data is back.")
