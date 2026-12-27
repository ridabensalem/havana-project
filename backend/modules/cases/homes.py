"""Reads homes, applications and who lives where. Another case team is only a number."""

from calendar import monthrange
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID

from django.conf import settings
from django.db.models import Q, QuerySet
from django.http import Http404

from modules.access.api import Actor, SiteName, staff_names
from modules.cases.models import (
    Answer,
    Application,
    Case,
    FollowUp,
    Home,
    RentHelp,
    Stage,
    TeamMember,
    Tenancy,
)
from modules.cases.selectors import guest_names, sites_of, team_cases, today
from modules.core import clock, rls
from modules.core.demo import demo_id

# After so many months a guest counts as at home.
MONTHS_TO_STAY = 6
STAGES = list(Stage.values)
OPEN = Q(stopped_on=None) & ~Q(answer=Answer.NO)


def later(day: date, months: int) -> date:
    """The same day some months later, or the last day of a shorter month."""
    count = day.year * 12 + day.month - 1 + months
    year, month = divmod(count, 12)
    return date(year, month + 1, min(day.day, monthrange(year, month + 1)[1]))


def paid(helped: Sequence[tuple[date, int, date]], starts_on: date, upto: date) -> tuple[int, int]:
    """How many monthly payments were due by this day, and how much they were together.

    Each row of `helped` says from when, how much, and until when. The newest row counts.
    """
    months = cents = 0
    turn = 0
    while (day := later(starts_on, turn)) <= upto:
        turn += 1
        rows = [row for row in helped if row[0] <= day]
        if rows and rows[-1][1] and day <= rows[-1][2]:
            months += 1
            cents += rows[-1][1]
    return months, cents


def site_of(actor: Actor) -> SiteName:
    return next(iter(sites_of(actor).values()))


def open_homes(actor: Actor) -> QuerySet[Home]:
    organisations = {site.organisation_id for site in sites_of(actor).values()}
    return Home.objects.filter(organisation_id__in=organisations)


def home(actor: Actor, ref: str) -> Home:
    try:
        pk = UUID(ref)
    except ValueError:
        if not settings.DEMO_MODE:
            raise Http404 from None
        pk = demo_id("home", ref)  # The design names these addresses.
    found = open_homes(actor).filter(pk=pk).first()
    if found is None:
        raise Http404
    return found


def application(actor: Actor, application_id: UUID) -> Application:
    found = Application.objects.filter(pk=application_id, case__in=team_cases(actor))
    row = found.select_related("home", "case", "visit").first()
    if row is None:
        raise Http404
    return row


def tenancy(actor: Actor, tenancy_id: UUID) -> Tenancy:
    found = Tenancy.objects.filter(pk=tenancy_id, case__in=team_cases(actor))
    row = found.select_related("home", "case").first()
    if row is None:
        raise Http404
    return row


def keeps_home(case: Case, stage: str) -> str:
    """The form about the plan may not take a home away. Only a visit says someone moved out."""
    lives = Tenancy.objects.filter(case=case, ended_on=None).exists()
    if lives and STAGES.index(stage) < STAGES.index(Stage.MOVED_IN):
        return case.stage
    return stage


def _facts(row: Home) -> dict[str, Any]:
    keys = ("id", "address", "people", "floor", "step_free", "heating", "rent_cents", "free_from")
    return {key: getattr(row, key) for key in keys}


def _applies(row: Application, name: str) -> dict[str, Any]:
    return {
        "id": row.pk,
        "case": row.case_id,
        "guest": name,
        "visit_on": row.visit and row.visit.due,
        "visited_on": row.visit and row.visit.done_on,
        "sent_on": row.sent_on,
        "answer": row.answer,
        "answered_on": row.answered_on,
    }


def _applications(
    actor: Actor, homes: Iterable[UUID]
) -> tuple[dict[UUID, list[dict[str, Any]]], dict[UUID, list[date | None]]]:
    """Those of my teams, and for the others only the day they were sent."""
    rows = Application.objects.filter(OPEN, home_id__in=homes, case__in=team_cases(actor))
    mine = list(rows.select_related("case", "visit").order_by("visit__due", "pk"))
    names = guest_names(row.case.guest_id for row in mine)
    shown: dict[UUID, list[dict[str, Any]]] = defaultdict(list)
    for row in mine:
        shown[row.home_id].append(_applies(row, names[row.case.guest_id]))
    others: dict[UUID, list[date | None]] = defaultdict(list)
    with rls.system():
        theirs = Application.objects.filter(OPEN, home_id__in=homes)
        rest = theirs.exclude(pk__in=[row.pk for row in mine]).order_by("sent_on", "pk")
        for home_id, sent_on in rest.values_list("home_id", "sent_on"):
            others[home_id].append(sent_on)
    return shown, others


def is_free(row: Home) -> bool:
    with rls.system():
        lived_in = Tenancy.objects.filter(home=row, ended_on=None).exists()
    return row.gone_at is None and not lived_in


def _taken() -> set[UUID]:
    with rls.system():
        return set(Tenancy.objects.filter(ended_on=None).values_list("home_id", flat=True))


def everything(actor: Actor) -> dict[str, Any]:
    homes = list(
        open_homes(actor).filter(gone_at=None).exclude(pk__in=_taken()).order_by("free_from", "pk")
    )
    mine, others = _applications(actor, [row.pk for row in homes])
    # First the homes that someone of my teams looks at.
    homes.sort(key=lambda row: (row.pk not in mine, _first_visit(mine.get(row.pk, []))))
    rows = Tenancy.objects.filter(ended_on=None, case__in=team_cases(actor))
    lived_in = list(rows.select_related("home", "case").order_by("starts_on", "pk"))
    names = guest_names(row.case.guest_id for row in lived_in)
    site = site_of(actor)
    return {
        "site": site,
        "now": clock.now(),
        "today": today(site),
        "homes": [
            {**_facts(row), "applications": mine.get(row.pk, []), "others": others.get(row.pk, [])}
            for row in homes
        ],
        "lived_in": [
            {
                "id": row.pk,
                "guest": names[row.case.guest_id],
                "address": row.home.address,
                "starts_on": row.starts_on,
                "help_until": _help_until(row, today(site)),
                "next_visit": row.followup_set.filter(visited_on=None)
                .order_by("planned_on")
                .values_list("planned_on", flat=True)
                .first(),
            }
            for row in lived_in
        ],
    }


def _first_visit(applications: list[dict[str, Any]]) -> date:
    days = [row["visit_on"] for row in applications if row["visit_on"]]
    return min(days, default=date.max)


def one(actor: Actor, row: Home) -> dict[str, Any]:
    mine, others = _applications(actor, [row.pk])
    applied = mine.get(row.pk, [])
    here = {item["case"] for item in applied}
    housed = Tenancy.objects.filter(ended_on=None).values("case_id")
    looking = list(team_cases(actor).exclude(pk__in=housed).exclude(pk__in=here))
    looking = [case for case in looking if case.closed_at is None]
    names = guest_names(case.guest_id for case in looking)
    elsewhere: dict[UUID, int] = defaultdict(int)
    for case_id in Application.objects.filter(OPEN, case__in=looking).values_list(
        "case_id", flat=True
    ):
        elsewhere[case_id] += 1
    site = site_of(actor)
    return {
        **_facts(row),
        "landlord": row.landlord,
        "taken": not is_free(row),
        "site": site,
        "now": clock.now(),
        "today": today(site),
        "applications": applied,
        "others": [{"sent_on": sent_on} for sent_on in others.get(row.pk, [])],
        "guests": sorted(
            (
                {"case": case.pk, "guest": names[case.guest_id], "elsewhere": elsewhere[case.pk]}
                for case in looking
            ),
            key=lambda entry: str(entry["guest"]).casefold(),
        ),
        "me": staff_names([UUID(actor.staff_id)])[UUID(actor.staff_id)],
    }


def _help(row: Tenancy, day: date) -> RentHelp | None:
    """What we pay now, or from the day of moving in."""
    newest = RentHelp.objects.filter(tenancy=row).order_by("-from_on", "-pk").first()
    if newest is None or row.ended_on or not newest.cents or newest.until < day:
        return None
    return newest


def _help_until(row: Tenancy, day: date) -> date | None:
    helped = _help(row, day)
    return helped.until if helped else None


def at_home(actor: Actor, row: Tenancy) -> dict[str, Any]:
    site = sites_of(actor)[row.case.site_id]
    day = today(site)
    helped = RentHelp.objects.filter(tenancy=row).order_by("from_on", "pk")
    months, cents = paid(
        list(helped.values_list("from_on", "cents", "until")),
        row.starts_on,
        min(day, row.ended_on or day),
    )
    now_helped = _help(row, day)
    visits = list(FollowUp.objects.filter(tenancy=row).order_by("planned_on", "pk"))
    team = TeamMember.objects.filter(case=row.case, ended_at=None).order_by("joined_at", "pk")
    people = list(team.values_list("staff_id", flat=True))
    staff = staff_names(
        {*people, *(visit.visited_by_id for visit in visits if visit.visited_by_id)}
    )
    return {
        "id": row.pk,
        "case": row.case_id,
        "guest": guest_names([row.case.guest_id])[row.case.guest_id],
        "address": row.home.address,
        "site": site,
        "now": clock.now(),
        "today": day,
        "starts_on": row.starts_on,
        "ended_on": row.ended_on,
        "rent_cents": row.rent_cents,
        "help": now_helped and {"cents": now_helped.cents, "until": now_helped.until},
        "paid_cents": cents,
        "paid_months": months,
        "team": [staff[person] for person in people],
        "visits": [
            {
                "id": visit.pk,
                "after": visit.after,
                "planned_on": visit.planned_on,
                "visited_on": visit.visited_on,
                "by": staff[visit.visited_by_id] if visit.visited_by_id else "",
                "result": visit.result or None,
                "note": visit.note,
            }
            for visit in visits
        ],
    }


@dataclass(frozen=True)
class Housed:
    """One guest who moved into a home."""

    # From the start of the case plan to the day of moving in.
    days: int
    still_home: bool


def housed(site_id: UUID | str, first: date, last: date) -> list[Housed]:
    """Who moved in between these days, each guest once, with the newest home.

    Only for counting, and only as the system. Nobody outside a case team learns who it is.
    """
    rows = Tenancy.objects.filter(case__site_id=site_id, starts_on__range=(first, last))
    newest = {row.case_id: row for row in rows.select_related("case").order_by("starts_on", "pk")}
    return [
        Housed(
            days=max((row.starts_on - row.case.started_at.date()).days, 0),
            still_home=row.ended_on is None and later(row.starts_on, MONTHS_TO_STAY) <= last,
        )
        for row in newest.values()
    ]
