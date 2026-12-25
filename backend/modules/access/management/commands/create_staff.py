from argparse import ArgumentParser
from getpass import getpass
from typing import Any

from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.core.management import BaseCommand, CommandError
from django.db import IntegrityError

from modules.access.models import Role
from modules.access.services import create_staff


class Command(BaseCommand):
    help = "Create a staff account. It asks for the password."

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("email")
        parser.add_argument("name")
        parser.add_argument("role", choices=Role.values)
        parser.add_argument("--site", help="needed for roles at one shelter")
        parser.add_argument("--organisation", default="havana-home-residence")

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            create_staff(
                email=options["email"],
                name=options["name"],
                password=getpass("Password: "),
                role=Role(options["role"]),
                organisation=options["organisation"],
                site=options["site"],
            )
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from error
        except ObjectDoesNotExist as error:
            raise CommandError("There is no such site or organisation.") from error
        except IntegrityError as error:
            raise CommandError("The email is in use, or this role needs --site.") from error
        self.stdout.write("Created. They set up their phone when they first sign in.")
