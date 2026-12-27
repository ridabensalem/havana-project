"""Rosa's case in design/demo-data.json."""

from datetime import UTC, date, datetime, time
from typing import Any
from uuid import UUID

from django.utils.text import slugify

from modules.cases.models import (
    Application,
    Case,
    EmergencyAccess,
    Goal,
    Home,
    Note,
    NoteVersion,
    Stage,
    Task,
    TeamMember,
)
from modules.core.demo import demo_id


def clear(data: dict[str, Any]) -> None:
    """Before guests and staff, because cases point at them. Also cases that visitors added."""
    organisation = demo_id("organisation", slugify(data["organisation"]))
    EmergencyAccess.objects.filter(case__organisation_id=organisation).delete()
    Case.objects.filter(organisation_id=organisation).delete()
    Home.objects.filter(organisation_id=organisation).delete()


# Address, people, floor, no stairs, heating, rent, free from, who rents it out.
HOMES = (
    ("Mill Lane 4", 1, 0, True, True, 48_000, "2027-01-04", "Mill Lane Housing Association"),
    ("Garden Row 11", 1, 2, True, True, 45_500, "2026-12-20", "Garden Row Homes"),
    ("Station Court 3", 4, 1, False, False, 72_000, "2027-02-01", "Station Court Homes"),
)


def _homes(rosa: Case, amira: UUID) -> None:
    """Rosa wants to see two of them. The visits are steps of the plan already."""
    keys = ("address", "people", "floor", "step_free", "heating", "rent_cents")
    for *facts, free_from, landlord in HOMES:
        address = str(facts[0])
        home = Home.objects.create(
            id=demo_id("home", slugify(address)),
            organisation_id=rosa.organisation_id,
            **dict(zip(keys, facts, strict=True)),
            free_from=_on(free_from),
            landlord=landlord,
            added_by_id=amira,
        )
        visit = Task.objects.filter(case=rosa, text=f"Visit {address}").first()
        if visit:
            Application.objects.create(
                id=demo_id("application", address), case=rosa, home=home, visit=visit
            )


def _on(day: str) -> date:
    return date.fromisoformat(day)


def seed(data: dict[str, Any]) -> None:
    # Closed a year ago. The page about keeping records says that it is deleted tonight.
    Case.objects.create(
        id=demo_id("case", "Rune"),
        organisation_id=demo_id("organisation", slugify(data["organisation"])),
        site_id=demo_id("site", "harbour-street"),
        guest_id=demo_id("guest", "Rune"),
        stage=Stage.STILL_HOME,
        started_at=datetime(2025, 9, 2, 10, tzinfo=UTC),
        closed_at=datetime(2025, 12, 10, 10, tzinfo=UTC),
    )
    rosa = data["case_rosa"]
    started = datetime.combine(_on(rosa["arrived"]), time(19), UTC)
    staff = {
        person["name"].split()[0]: demo_id("staff", person["persona"]) for person in data["staff"]
    }
    case = Case.objects.create(
        id=demo_id("case", rosa["guest"]),
        organisation_id=demo_id("organisation", slugify(data["organisation"])),
        site_id=demo_id("site", "harbour-street"),
        guest_id=demo_id("guest", rosa["guest"]),
        stage=Stage.PLAN_MADE,
        started_at=started,
    )
    for place, name in enumerate(rosa["team"]):
        TeamMember.objects.create(
            id=demo_id("team", name),
            case=case,
            staff_id=staff[name],
            joined_at=started.replace(minute=place),
        )
    for entry in rosa["goals"]:
        goal = Goal.objects.create(
            id=demo_id("goal", entry["area"]),
            case=case,
            area=entry["area"].lower(),
            text=entry["goal"],
        )
        for place, step in enumerate(entry["tasks"]):
            Task.objects.create(
                id=demo_id("task", step["text"]),
                case=case,
                goal=goal,
                text=step["text"],
                due=_on(step["due"]) if step.get("due") else None,
                done_on=_on(step["done"]) if step.get("done") else None,
                place=place,
            )
    _homes(case, staff["Amira"])
    for entry in rosa["notes"]:
        written = datetime.combine(_on(entry["date"]), time(17, 30), UTC)
        note = Note.objects.create(
            id=demo_id("note", entry["by"]),
            case=case,
            author_id=staff[entry["by"]],
            written_at=written,
        )
        NoteVersion.objects.create(
            id=demo_id("note version", entry["by"]),
            case=case,
            note=note,
            number=1,
            text=entry["text"],
            saved_at=written,
        )
