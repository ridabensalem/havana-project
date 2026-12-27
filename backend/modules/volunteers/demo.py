"""The shifts in design/demo-data.json, and three invented volunteers."""

from datetime import datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from django.db.backends.postgresql.psycopg_any import DateTimeTZRange

from modules.core import clock
from modules.core.demo import demo_id
from modules.volunteers.models import HeldSkill, Link, Shift, Signup, Skill, Volunteer
from modules.volunteers.services import code_for

SKILLS = {
    "No experience needed": "",
    "Food hygiene certificate": Skill.FOOD_HYGIENE,
    "Driving licence and training": Skill.DRIVING,
}
COMING = {
    "Serve dinner": ["Mina Falk", "Otto Brand"],
    "Cook for the shared table": ["Ines Roth"],
}


def clear(data: dict[str, Any]) -> None:
    # In this order, because a shift with a signup cannot be removed.
    for model in (Link, Signup, Volunteer, Shift):
        model._default_manager.all().delete()


def _seed_night_team(night: dict[str, Any]) -> None:
    """The design gives two short names. The rest of each name is invented."""
    start = clock.DEMO_EVENING.replace(hour=18, minute=0)
    end = start + timedelta(hours=14)
    shift = Shift.objects.create(
        id=demo_id("shift", "Night team"),
        site_id=demo_id("site", "harbour-street"),
        code=code_for("Night team", start),
        name="Night team",
        starts_at=start,
        ends_at=end,
        places=night["teams"][2]["needed"],
        on_arrival="Ring the bell",
        published_by_id=demo_id("staff", "helena"),
    )
    for person in ("Ines Paro", "Karim Bell"):
        volunteer = Volunteer.objects.create(
            id=demo_id("volunteer", person),
            name=person,
            email=f"{person.lower().replace(' ', '.')}@example.org",
            created_at=clock.DEMO_EVENING,
        )
        Signup.objects.create(
            id=demo_id("signup", person),
            shift=shift,
            volunteer=volunteer,
            period=DateTimeTZRange(start, end),
        )


def seed(data: dict[str, Any]) -> None:
    _seed_night_team(data["cold_night"])
    for row in data["public"]["shifts"]:
        name, people = row["name"], COMING.get(row["name"], [])
        start = datetime.fromisoformat(row["start"]).replace(tzinfo=ZoneInfo("UTC"))
        end = datetime.combine(start, time.fromisoformat(row["end"]), start.tzinfo)
        shift = Shift.objects.create(
            id=demo_id("shift", name),
            site_id=demo_id("site", "harbour-street"),
            code=code_for(name, start),
            name=name,
            starts_at=start,
            ends_at=end,
            places=row["places_left"] + len(people),
            skill=SKILLS[row["needs"]],
            on_arrival="Ring the bell and ask for the kitchen" if people else "Ring the bell",
            published_by_id=demo_id("staff", "helena"),
        )
        for person in people:
            volunteer = Volunteer.objects.create(
                id=demo_id("volunteer", person),
                name=person,
                email=f"{person.split()[0].lower()}@example.org",
                created_at=clock.DEMO_EVENING,
            )
            Signup.objects.create(
                id=demo_id("signup", person),
                shift=shift,
                volunteer=volunteer,
                period=DateTimeTZRange(start, end),
            )
            if shift.skill:
                HeldSkill.objects.create(volunteer=volunteer, skill=shift.skill)
