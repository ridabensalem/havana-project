"""Everything that changes a case.

The team changes its cases as itself, so row-level security checks each change again. Starting
a case and opening one with a reason run as the system, because nobody is in the team yet.
"""

from collections.abc import Iterable, Mapping
from datetime import timedelta
from typing import Any
from uuid import UUID

from cryptography.fernet import Fernet
from django.conf import settings
from django.core.cache import cache
from django.http import Http404

from modules.access.api import Actor, Role, SiteName, record, staff_with_role
from modules.beds import api as beds
from modules.cases import homes, selectors
from modules.cases.models import (
    Case,
    EmergencyAccess,
    Goal,
    Note,
    NoteVersion,
    NoticeSeen,
    Paper,
    Referral,
    Stage,
    Task,
    TeamMember,
)
from modules.core import clock, rls
from modules.core.errors import ApiError
from modules.guests import api as guests

READ_FOR = timedelta(hours=1)
RECORD_VIEW_EVERY = timedelta(minutes=15)


def _log(action: str, actor: Actor, case: Case | EmergencyAccess, reason: str = "") -> None:
    site = selectors.sites_of(actor)[case.site_id]
    record(
        action,
        organisation_id=site.organisation_id,
        site_id=case.site_id,
        staff_id=actor.staff_id,
        guest_id=case.guest_id,
        reason=reason,
    )


def note_view(actor: Actor, case: Case) -> None:
    """The page refreshes itself, so one record covers a while of reading."""
    key = f"case-viewed:{actor.staff_id}:{case.pk}"
    if cache.add(key, 1, timeout=int(RECORD_VIEW_EVERY.total_seconds())):
        _log("case_opened", actor, case)


def _may_join(site: SiteName, staff_id: UUID) -> bool:
    return staff_id in staff_with_role(Role.CASE_WORKER, site.id)


def start(actor: Actor, guest_id: UUID, goals: Any, team: Iterable[UUID]) -> Case:
    site, _ = selectors.to_start(actor, guest_id)
    people = {UUID(actor.staff_id), *team}
    if not all(_may_join(site, person) for person in people):
        raise Http404
    now = clock.now()
    with rls.system():
        guests.lock_guest(guest_id)
        if Case.objects.filter(site_id=site.id, guest_id=guest_id).exists():
            raise ApiError("has_plan", "This guest has a plan already.", status=409)
        case = Case.objects.create(
            organisation_id=site.organisation_id,
            site_id=UUID(site.id),
            guest_id=guest_id,
            started_at=now,
        )
        TeamMember.objects.bulk_create(
            TeamMember(case=case, staff_id=person, joined_at=now) for person in people
        )
        _save_goals(case, goals)
    _log("case_started", actor, case)
    return case


def _lock(case: Case) -> Case:
    return Case.objects.select_for_update().get(pk=case.pk)


def change_plan(actor: Actor, case: Case, form: Mapping[str, Any]) -> None:
    case = _lock(case)
    if case.version != form["version"]:
        raise ApiError("changed_meanwhile", "This changed. Look again.", status=409)
    case.stage, case.version = Stage(homes.keeps_home(case, form["stage"])), case.version + 1
    is_done = case.stage == Stage.STILL_HOME
    case.closed_at = (case.closed_at or clock.now()) if is_done else None
    case.save(update_fields=["stage", "version", "closed_at"])
    _save_goals(case, form["goals"])
    _log("plan_changed", actor, case)


def _save_goals(case: Case, goals: Iterable[Mapping[str, Any]]) -> None:
    """The form has the open steps only. Steps that are done stay, also without their goal."""
    before = {goal.area: goal for goal in Goal.objects.filter(case=case)}
    tasks = {task.pk: task for task in Task.objects.filter(case=case, done_on=None)}
    kept = set()
    for form in goals:
        goal = before.pop(form["area"], None) or Goal(case=case, area=form["area"])
        goal.text = form["text"]
        goal.save()
        for place, step in enumerate(form["steps"]):
            task = tasks.get(step["id"]) if "id" in step else Task(case=case)
            if task is None:
                if Task.objects.filter(case=case, pk=step["id"]).exists():
                    continue  # A colleague ticked it a moment ago.
                raise ApiError("changed_meanwhile", "This changed. Look again.", status=409)
            task.goal, task.text, task.due, task.place = goal, step["text"], step["due"], place
            task.save()
            kept.add(task.pk)
    Task.objects.filter(pk__in=tasks.keys() - kept).delete()
    empty = Goal.objects.filter(pk__in=[goal.pk for goal in before.values()])
    empty.exclude(tasks__isnull=False).delete()


def tick(actor: Actor, task_id: UUID, *, done: bool) -> Task:
    found = Task.objects.select_for_update().filter(
        pk=task_id, case__in=selectors.team_cases(actor)
    )
    task = found.first()
    if task is None:
        raise Http404
    if done != (task.done_on is not None):
        case = Case.objects.get(pk=task.case_id)
        task.done_on = selectors.today(selectors.sites_of(actor)[case.site_id]) if done else None
        task.save(update_fields=["done_on"])
        _log("plan_step_done" if done else "plan_step_undone", actor, case)
    return task


def join(actor: Actor, case: Case, staff_id: UUID) -> None:
    case = _lock(case)
    if not _may_join(selectors.sites_of(actor)[case.site_id], staff_id):
        raise Http404
    if not TeamMember.objects.filter(case=case, staff_id=staff_id, ended_at=None).exists():
        TeamMember.objects.create(case=case, staff_id=staff_id, joined_at=clock.now())
        _log("case_team_joined", actor, case)


def leave(actor: Actor, case: Case, staff_id: UUID) -> None:
    case = _lock(case)
    team = TeamMember.objects.filter(case=case, ended_at=None)
    others = set(team.values_list("staff_id", flat=True)) - {staff_id}
    if not any(_may_join(selectors.sites_of(actor)[case.site_id], person) for person in others):
        raise ApiError("last_in_team", "Add a colleague before the last one leaves.", status=409)
    if team.filter(staff_id=staff_id).update(ended_at=clock.now()):
        _log("case_team_left", actor, case)


def add_note(actor: Actor, case: Case, text: str) -> Note:
    now = clock.now()
    note = Note.objects.create(case=case, author_id=UUID(actor.staff_id), written_at=now)
    NoteVersion.objects.create(case=case, note=note, number=1, text=text, saved_at=now)
    _log("note_added", actor, case)
    return note


def change_note(actor: Actor, note_id: UUID, *, text: str, version: int) -> None:
    note, case, _ = selectors.note(actor, note_id)
    if str(note.author_id) != actor.staff_id:
        raise ApiError("not_your_note", "Only the writer changes a note.", status=409)
    Note.objects.select_for_update().get(pk=note.pk)
    newest = NoteVersion.objects.filter(note=note).order_by("-number")[0]
    if newest.number != version:
        raise ApiError("changed_meanwhile", "This changed. Look again.", status=409)
    if newest.text != text:
        NoteVersion.objects.create(
            case=case, note=note, number=version + 1, text=text, saved_at=clock.now()
        )
        _log("note_changed", actor, case)


def refer(actor: Actor, case: Case, form: Mapping[str, Any]) -> Referral:
    referral = Referral.objects.create(
        case=case,
        to=form["to"],
        area=form["area"],
        text=form["text"],
        remind_on=form.get("remind_on"),
        made_by_id=UUID(actor.staff_id),
        made_at=clock.now(),
    )
    _log("referral_made", actor, case)
    return referral


def save_answer(actor: Actor, referral: Referral, answer: str) -> None:
    if referral.answer != answer:
        referral.answer = answer
        referral.save(update_fields=["answer"])
        _log("referral_answered", actor, referral.case)


def _key() -> Fernet:
    return Fernet(settings.PAPERS_KEY)


def add_paper(actor: Actor, case: Case, *, kind: str, content: bytes, content_type: str) -> Paper:
    paper = Paper.objects.create(
        case=case,
        kind=kind,
        content=_key().encrypt(content),
        content_type=content_type,
        size=len(content),
        added_by_id=UUID(actor.staff_id),
        added_at=clock.now(),
    )
    _log("paper_added", actor, case)
    return paper


def open_paper(actor: Actor, paper: Paper) -> bytes:
    _log("paper_opened", actor, paper.case)
    return _key().decrypt(bytes(paper.content))


def delete_paper(actor: Actor, paper: Paper) -> None:
    _log("paper_deleted", actor, paper.case)
    paper.delete()


def open_with_reason(actor: Actor, who: str, reason: str) -> tuple[UUID | None, int]:
    """Read a case of another team for one hour. A wrong name is recorded too.

    Only an exact nickname or bed number finds a case, so nobody can look around here.
    """
    sites = selectors.sites_of(actor)
    wanted = who.strip().casefold()
    with rls.system():
        cases = list(Case.objects.filter(site_id__in=sites).order_by("pk"))
        names = guests.nicknames(case.guest_id for case in cases)
        stays = {site_id: beds.stays_at(site_id) for site_id in sites}
    in_bed = [
        case
        for case in cases
        if (stay := stays[case.site_id].get(case.guest_id))
        and stay.until is None
        and stay.bed.casefold() == wanted
    ]
    found = in_bed or [case for case in cases if names[case.guest_id].casefold() == wanted]
    if len(found) != 1:
        site = next(iter(sites.values()))
        record(
            "case_not_found",
            organisation_id=site.organisation_id,
            site_id=site.id,
            staff_id=actor.staff_id,
            reason=reason,
        )
        return None, len(found)
    [case] = found
    if selectors.team_cases(actor).filter(pk=case.pk).exists():
        return case.pk, 1
    now = clock.now()
    with rls.system():
        EmergencyAccess.objects.create(
            case=case,
            site_id=case.site_id,
            guest_id=case.guest_id,
            staff_id=UUID(actor.staff_id),
            reason=reason,
            starts_at=now,
            ends_at=now + READ_FOR,
        )
    _log("case_opened_with_reason", actor, case, reason)
    return case.pk, 1


def close_access(actor: Actor, ref: str) -> None:
    case, access = selectors.readable_case(actor, ref)
    if access:
        now = clock.now()
        with rls.system():
            EmergencyAccess.objects.filter(
                case=case, staff_id=UUID(actor.staff_id), ends_at__gt=now
            ).update(ends_at=now)
        _log("case_closed_early", actor, case)


def see_notice(actor: Actor, access_id: UUID) -> None:
    if access_id not in {notice["id"] for notice in selectors.notices(actor)}:
        raise Http404
    NoticeSeen.objects.create(access_id=access_id, staff_id=UUID(actor.staff_id))
