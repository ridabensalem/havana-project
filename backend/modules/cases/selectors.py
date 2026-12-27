"""Everything that reads cases. The team may read all of it, others one hour with a reason."""

from collections import defaultdict
from collections.abc import Iterable
from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import Q, QuerySet
from django.http import Http404

from modules.access.api import Actor, Role, SiteName, staff_names, staff_with_role, who_opened
from modules.beds import api as beds
from modules.cases.models import (
    Answer,
    Area,
    Case,
    EmergencyAccess,
    FollowUp,
    Goal,
    Note,
    NoteVersion,
    NoticeSeen,
    Paper,
    Referral,
    Stage,
    Task,
    TeamMember,
    Tenancy,
)
from modules.core import clock, rls
from modules.core.demo import demo_id
from modules.guests import api as guests

NOTICES_FOR = timedelta(days=7)
# A person who is looking now is no news. Their earlier visits are.
THIS_VISIT = timedelta(minutes=15)
OPENED = {
    "case_opened": "team",
    "case_opened_with_reason": "with_reason",
    "guest_viewed": "bed_details",
    "guest_completed": "bed_details",
}


def sites_of(actor: Actor) -> dict[UUID, SiteName]:
    return {
        UUID(site.id): site
        for held in actor.held
        if held.role == Role.CASE_WORKER
        for site in held.sites
    }


def today(site: SiteName) -> date:
    return clock.now().astimezone(ZoneInfo(site.timezone)).date()


def day_of(moment: datetime, site: SiteName) -> date:
    return moment.astimezone(ZoneInfo(site.timezone)).date()


def team_cases(actor: Actor) -> QuerySet[Case]:
    mine = TeamMember.objects.filter(staff_id=UUID(actor.staff_id), ended_at=None).values("case_id")
    return Case.objects.filter(site_id__in=actor.site_ids(Role.CASE_WORKER), pk__in=mine)


def _case_id(ref: str) -> UUID:
    if settings.DEMO_MODE and ref == "rosa":  # The design names this address.
        return demo_id("case", "Rosa")
    try:
        return UUID(ref)
    except ValueError:
        raise Http404 from None


def team_case(actor: Actor, ref: str) -> Case:
    case = team_cases(actor).filter(pk=_case_id(ref)).first()
    if case is None:
        raise Http404
    return case


def open_access(actor: Actor, case_id: UUID) -> EmergencyAccess | None:
    now = clock.now()
    return (
        EmergencyAccess.objects.filter(
            case_id=case_id, staff_id=UUID(actor.staff_id), starts_at__lte=now, ends_at__gt=now
        )
        .filter(site_id__in=actor.site_ids(Role.CASE_WORKER))
        .order_by("-ends_at")
        .first()
    )


def readable_case(actor: Actor, ref: str) -> tuple[Case, EmergencyAccess | None]:
    case = team_cases(actor).filter(pk=_case_id(ref)).first()
    if case:
        return case, None
    access = open_access(actor, _case_id(ref))
    if access is None:
        raise Http404
    return Case.objects.get(pk=access.case_id), access


def guest_names(ids: Iterable[UUID]) -> dict[UUID, str]:
    """Only for guests of cases that the caller has checked."""
    with rls.system():
        return guests.nicknames(ids)


def short(name: str) -> str:
    """Colleagues call each other by first name."""
    return name.split()[0]


def _team(case_ids: Iterable[UUID]) -> dict[UUID, list[UUID]]:
    team: dict[UUID, list[UUID]] = defaultdict(list)
    rows = TeamMember.objects.filter(case_id__in=list(case_ids), ended_at=None)
    for row in rows.order_by("joined_at", "pk"):
        team[row.case_id].append(row.staff_id)
    return team


def _days(stay: beds.Stay | None, site: SiteName) -> int | None:
    return (today(site) - day_of(stay.since, site)).days + 1 if stay else None


def step(task: Task) -> dict[str, Any]:
    return {
        "id": task.pk,
        "text": task.text,
        "due": task.due,
        "done_on": task.done_on,
        "home": hasattr(task, "for_home"),
    }


def _stage(case: Case, site: SiteName) -> str:
    """A day in the future is planned, not lived."""
    if case.stage == Stage.MOVED_IN:
        with rls.system():
            row = Tenancy.objects.filter(case=case, ended_on=None).first()
        if row and row.starts_on > today(site):
            return Stage.APPLICATION_ACCEPTED
    return case.stage


def _without_plan(sites: dict[UUID, SiteName]) -> list[dict[str, Any]]:
    """Guests who sleep here and have no case here. Only what staff need to start one."""
    found: list[dict[str, Any]] = []
    for site_id, site in sites.items():
        with rls.system():
            stays = beds.stays_at(site_id)
            planned = set(Case.objects.filter(site_id=site_id).values_list("guest_id", flat=True))
        found += [
            {"guest": guest, "bed": stay.bed, "since": stay.since, "day": _days(stay, site)}
            for guest, stay in stays.items()
            if stay.until is None and guest not in planned
        ]
    names = guest_names([entry["guest"] for entry in found])
    found.sort(key=lambda entry: (entry["since"], entry["bed"]))
    return [{**entry, "name": names[entry["guest"]]} for entry in found]


def _site_shown(actor: Actor) -> SiteName:
    return next(iter(sites_of(actor).values()))


def _with_guests(
    cases: list[Case], sites: dict[UUID, SiteName]
) -> Iterable[tuple[Case, SiteName, str, beds.Stay | None]]:
    names = guest_names(case.guest_id for case in cases)
    with rls.system():
        # Only stays at the shelter of the case. A stay elsewhere is not ours to tell.
        stays = {site_id: beds.stays_at(site_id) for site_id in {case.site_id for case in cases}}
    for case in cases:
        stay = stays[case.site_id].get(case.guest_id)
        yield case, sites[case.site_id], names[case.guest_id], stay


def my_cases(actor: Actor) -> dict[str, Any]:
    sites = sites_of(actor)
    cases = list(team_cases(actor).order_by("started_at", "pk"))
    team = _team(case.pk for case in cases)
    staff = staff_names({person for people in team.values() for person in people})
    next_steps: dict[UUID, Task] = {}
    open_tasks = Task.objects.filter(case__in=cases, done_on=None, due__isnull=False)
    for task in open_tasks.order_by("-due", "-place"):
        next_steps[task.case_id] = task
    return {
        "site": _site_shown(actor),
        "now": clock.now(),
        "cases": [
            {
                "id": case.pk,
                "guest": name,
                "bed": stay.bed if stay and stay.until is None else None,
                "day": _days(stay, site),
                "team": [short(staff[person]) for person in team[case.pk]],
                "next": next_steps.get(case.pk) and step(next_steps[case.pk]),
            }
            for case, site, name, stay in _with_guests(cases, sites)
        ],
        "without_plan": _without_plan(sites),
    }


def to_start(actor: Actor, guest_id: UUID) -> tuple[SiteName, dict[str, Any]]:
    """A guest who stays at one of my shelters. Raises 404 for anyone else."""
    for site_id, site in sites_of(actor).items():
        with rls.system():
            stay = beds.stays_at(site_id).get(guest_id)
        if stay and stay.until is None:
            return site, {
                "guest": guest_id,
                "name": guest_names([guest_id])[guest_id],
                "bed": stay.bed,
                "site": site,
                "day": _days(stay, site),
                "colleagues": colleagues(site.id, but_not={UUID(actor.staff_id)}),
            }
    raise Http404


def colleagues(site_id: str, *, but_not: set[UUID]) -> list[dict[str, Any]]:
    """Case workers of this shelter who can join a team."""
    found = staff_with_role(Role.CASE_WORKER, site_id)
    return [{"id": key, "name": name} for key, name in found.items() if key not in but_not]


def _goals(case: Case) -> list[dict[str, Any]]:
    order = list(Area.values)
    goals = sorted(
        Goal.objects.filter(case=case).prefetch_related("tasks__for_home"),
        key=lambda goal: order.index(goal.area),
    )
    return [
        {
            "area": goal.area,
            "text": goal.text,
            "steps": [step(task) for task in sorted(goal.tasks.all(), key=_place)],
        }
        for goal in goals
    ]


def _place(task: Task) -> tuple[bool, date, int]:
    """Done steps first, as they happened. Then in the order of the plan."""
    return (task.done_on is None, task.done_on or date.max, task.place)


def _notes(actor: Actor, case: Case) -> list[dict[str, Any]]:
    notes = list(Note.objects.filter(case=case).order_by("-written_at", "-pk"))
    newest: dict[UUID, NoteVersion] = {}
    for version in NoteVersion.objects.filter(note__in=notes).order_by("number"):
        newest[version.note_id] = version
    staff = staff_names({note.author_id for note in notes})
    return [
        {
            "id": note.pk,
            "by": short(staff[note.author_id]),
            "mine": str(note.author_id) == actor.staff_id,
            "written_at": note.written_at,
            "text": newest[note.pk].text,
            "version": newest[note.pk].number,
        }
        for note in notes
    ]


def plan(actor: Actor, case: Case, access: EmergencyAccess | None) -> dict[str, Any]:
    [(_, site, name, stay)] = _with_guests([case], sites_of(actor))
    with rls.system():
        facts = guests.facts(case.guest_id)
    team = _team([case.pk])[case.pk]
    staff = staff_names(team)
    now = clock.now()
    opened = who_opened(
        case.guest_id, OPENED, not_now=(actor.staff_id, "case_opened", now - THIS_VISIT)
    )
    return {
        "id": case.pk,
        "guest": name,
        "speaks": facts.speaks,
        "site": site,
        "now": now,
        "stay": stay,
        "day": _days(stay, site),
        "stage": _stage(case, site),
        "version": case.version,
        "goals": _goals(case),
        "team": [
            {
                "id": person,
                "name": staff[person],
                "short": short(staff[person]),
                "me": str(person) == actor.staff_id,
            }
            for person in team
        ],
        "colleagues": [] if access else colleagues(site.id, but_not=set(team)),
        "notes": _notes(actor, case),
        "opened_by": [
            {"name": item.name, "how": OPENED[item.action], "at": item.at} for item in opened
        ],
        "reading_until": access and access.ends_at,
    }


def note(actor: Actor, note_id: UUID) -> tuple[Note, Case, list[NoteVersion]]:
    found = Note.objects.filter(pk=note_id, case__in=team_cases(actor)).select_related("case")
    row = found.first()
    if row is None:
        raise Http404
    return row, row.case, list(row.versions.order_by("-number"))


def referral(actor: Actor, referral_id: UUID) -> Referral:
    found = Referral.objects.filter(pk=referral_id, case__in=team_cases(actor))
    row = found.select_related("case", "made_by").first()
    if row is None:
        raise Http404
    return row


def paper(actor: Actor, paper_id: UUID) -> Paper:
    found = Paper.objects.filter(pk=paper_id, case__in=team_cases(actor)).select_related("case")
    row = found.first()
    if row is None:
        raise Http404
    return row


def heading(case: Case, actor: Actor) -> dict[str, Any]:
    """What the pages around a case show above their form."""
    [(_, site, name, stay)] = _with_guests([case], sites_of(actor))
    here = stay if stay and stay.until is None else None
    team = [short(name) for name in staff_names(_team([case.pk])[case.pk]).values()]
    return {
        "id": case.pk,
        "guest": name,
        "bed": here and here.bed,
        "site": site,
        "now": clock.now(),
        "team": team,
    }


def reminders(actor: Actor) -> dict[str, Any]:
    """Steps with a date, and referrals that wait for an answer."""
    sites = sites_of(actor)
    cases = {case.pk: case for case in team_cases(actor)}
    names = guest_names(case.guest_id for case in cases.values())
    found: list[dict[str, Any]] = [
        {
            "kind": "step",
            "id": task.pk,
            "text": task.text,
            "area": task.goal.area,
            "due": task.due,
            "case": task.case_id,
        }
        for task in Task.objects.filter(
            case_id__in=cases, done_on=None, due__isnull=False
        ).select_related("goal")
    ] + [
        {
            "kind": "referral",
            "id": row.pk,
            "text": row.to,
            "area": row.area,
            "due": row.remind_on,
            "case": row.case_id,
        }
        for row in Referral.objects.filter(
            case_id__in=cases, answer=Answer.NONE, remind_on__isnull=False
        )
    ]
    found += [
        {
            "kind": "at_home",
            "id": row.pk,
            "text": row.tenancy.home.address,
            "area": Area.HOUSING,
            "due": row.planned_on,
            "case": row.case_id,
            "tenancy": row.tenancy_id,
        }
        for row in FollowUp.objects.filter(case_id__in=cases, visited_on=None).select_related(
            "tenancy__home"
        )
    ]
    for entry in found:
        entry["guest"] = names[cases[entry["case"]].guest_id]
    found.sort(key=lambda entry: (entry["due"], str(entry["text"])))
    site = next(iter(sites.values()))
    return {"site": site, "now": clock.now(), "today": today(site), "reminders": found}


def notices(actor: Actor) -> list[dict[str, Any]]:
    """Who opened a case with a reason, for the manager and the team, until they have seen it."""
    seen = NoticeSeen.objects.filter(staff_id=UUID(actor.staff_id)).values("access_id")
    rows = list(
        EmergencyAccess.objects.filter(
            Q(site_id__in=actor.site_ids(Role.SHELTER_MANAGER)) | Q(case__in=team_cases(actor)),
            starts_at__gt=clock.now() - NOTICES_FOR,
        )
        .exclude(pk__in=seen)
        .exclude(staff_id=UUID(actor.staff_id))
        .order_by("starts_at", "pk")
    )
    names = guest_names(row.guest_id for row in rows)
    staff = staff_names({row.staff_id for row in rows})
    zones = {UUID(site.id): site.timezone for held in actor.held for site in held.sites}
    return [
        {
            "id": row.pk,
            "staff": staff[row.staff_id],
            "guest": names[row.guest_id],
            "at": row.starts_at,
            "timezone": zones[row.site_id],
            "reason": row.reason,
        }
        for row in rows
    ]
