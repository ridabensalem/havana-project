"""Everything that changes homes, applications and tenancies.

The team works as itself, so row-level security checks each change again.
"""

from collections.abc import Mapping
from datetime import date, timedelta
from typing import Any
from uuid import UUID

from django.http import Http404

from modules.access.api import Actor, record
from modules.cases import homes, selectors
from modules.cases.models import (
    After,
    Answer,
    Application,
    Area,
    AtHome,
    Case,
    FollowUp,
    Goal,
    Home,
    RentHelp,
    Stage,
    Task,
    Tenancy,
)
from modules.cases.services import _lock, _log
from modules.core import clock, rls
from modules.core.errors import ApiError

CHANGED = ("changed_meanwhile", "This changed. Look again.")


def _refuse(code: str, text: str) -> ApiError:
    return ApiError(code, text, status=409)


def _record(action: str, actor: Actor, home: Home) -> None:
    site = homes.site_of(actor)
    record(
        action,
        organisation_id=home.organisation_id,
        site_id=site.id,
        staff_id=actor.staff_id,
    )


def save_home(actor: Actor, form: Mapping[str, Any], home: Home | None = None) -> Home:
    is_new = home is None
    if home is None:
        home = Home(
            organisation_id=homes.site_of(actor).organisation_id, added_by_id=UUID(actor.staff_id)
        )
    gone = form.get("gone", False)
    for key in form.keys() - {"gone"}:
        setattr(home, key, form[key])
    home.gone_at = (home.gone_at or clock.now()) if gone else None
    home.save()
    _record("home_added" if is_new else "home_changed", actor, home)
    return home


def _day(actor: Actor, case: Case) -> date:
    return selectors.today(selectors.sites_of(actor)[case.site_id])


def _set_stage(case: Case, stage: str) -> None:
    case.stage, case.version = Stage(stage), case.version + 1
    is_done = case.stage == Stage.STILL_HOME
    case.closed_at = (case.closed_at or clock.now()) if is_done else None
    case.save(update_fields=["stage", "version", "closed_at"])


def _follow_applications(case: Case) -> None:
    """The way home goes as far as the best application that is still open."""
    if case.stage in (Stage.MOVED_IN, Stage.STILL_HOME):
        return
    rows = Application.objects.filter(homes.OPEN, case=case).exclude(sent_on=None)
    answers = set(rows.values_list("answer", flat=True))
    if Answer.YES in answers:
        stage = Stage.APPLICATION_ACCEPTED
    else:
        stage = Stage.HOME_FOUND if answers else Stage.PLAN_MADE
    _set_stage(case, stage)


def plan_visit(actor: Actor, home: Home, case: Case, day: date, step: str) -> Application:
    case = _lock(case)
    if not homes.is_free(home):
        raise _refuse("home_taken", "Someone else has this home now.")
    if Application.objects.filter(homes.OPEN, case=case, home=home).exists():
        raise _refuse("applies_already", "This guest applies for this home already.")
    goal, _ = Goal.objects.get_or_create(case=case, area=Area.HOUSING, defaults={"text": step})
    task = Task.objects.create(
        case=case, goal=goal, text=step, due=day, place=Task.objects.filter(goal=goal).count()
    )
    made = Application.objects.create(case=case, home=home, visit=task)
    _set_stage(case, case.stage)
    _log("home_visit_planned", actor, case)
    return made


def _open(row: Application) -> Case:
    """Lock the case first, so that two people cannot answer at the same moment."""
    case = _lock(row.case)
    row.refresh_from_db()
    if (
        row.stopped_on
        or row.answer == Answer.NO
        or Tenancy.objects.filter(application=row).exists()
    ):
        raise _refuse(*CHANGED)
    return case


def sent(actor: Actor, row: Application) -> None:
    case = _open(row)
    if row.sent_on is None:
        row.sent_on = _day(actor, case)
        row.save(update_fields=["sent_on"])
        _follow_applications(case)
        _log("application_sent", actor, case)


def answered(actor: Actor, row: Application, *, yes: bool) -> None:
    case = _open(row)
    if row.sent_on is None:
        raise _refuse(*CHANGED)
    row.answer, row.answered_on = Answer.YES if yes else Answer.NO, _day(actor, case)
    row.save(update_fields=["answer", "answered_on"])
    _follow_applications(case)
    _log("application_answered", actor, case)


def _drop_visit(row: Application) -> None:
    """Nobody needs a reminder for a visit that no longer makes sense. A visit that was, stays."""
    task = row.visit
    if task is None or task.done_on:
        return
    goal = task.goal
    task.delete()
    row.visit = None
    # The goal was made for this visit only.
    if goal.text == task.text and not goal.tasks.exists():
        goal.delete()


def _stop(row: Application, day: date) -> None:
    _drop_visit(row)
    row.stopped_on = day
    row.save(update_fields=["stopped_on"])


def stop(actor: Actor, row: Application) -> None:
    case = _open(row)
    _stop(row, _day(actor, case))
    if row.sent_on:
        _follow_applications(case)
    else:
        _set_stage(case, case.stage)
    _log("application_stopped", actor, case)


def _helped(tenancy: Tenancy, day: date, cents: int, until: date) -> None:
    earlier = RentHelp.objects.filter(tenancy=tenancy, until__gte=day)
    earlier.filter(from_on__gte=day).delete()
    earlier.update(until=day - timedelta(days=1))
    if cents:
        RentHelp.objects.create(
            case_id=tenancy.case_id, tenancy=tenancy, from_on=day, cents=cents, until=until
        )


def move_in(actor: Actor, row: Application, form: Mapping[str, Any]) -> Tenancy:
    """Only after a yes. The database checks it again."""
    case = _lock(row.case)
    row.refresh_from_db()
    if row.answer != Answer.YES or row.stopped_on:
        raise _refuse("not_accepted", "The landlord has not accepted this application.")
    if Tenancy.objects.filter(application=row).exists():
        raise _refuse(*CHANGED)
    home = Home.objects.select_for_update().get(pk=row.home_id)
    with rls.system():
        if Tenancy.objects.filter(home=home, ended_on=None).exists():
            raise _refuse("home_taken", "Someone else has this home now.")
    start = form["starts_on"]
    keys = ("starts_on", "rent_cents", "bedding", "cooking", "contact")
    tenancy = Tenancy.objects.create(
        case=case, home=home, application=row, **{key: form[key] for key in keys}
    )
    if form["help_cents"]:
        _helped(tenancy, start, form["help_cents"], form["help_until"])
    days = (start + timedelta(days=7), *(homes.later(start, months) for months in (1, 3, 6)))
    FollowUp.objects.bulk_create(
        FollowUp(case=case, tenancy=tenancy, after=after, planned_on=day)
        for after, day in zip(After.values, days, strict=True)
    )
    for other in Application.objects.filter(homes.OPEN, case=case).exclude(pk=row.pk):
        _stop(other, _day(actor, case))
    _drop_visit(row)
    _set_stage(case, Stage.MOVED_IN)
    _log("moved_in", actor, case)
    return tenancy


def change_help(actor: Actor, tenancy: Tenancy, cents: int, until: date) -> None:
    case = _lock(tenancy.case)
    tenancy.refresh_from_db()
    if tenancy.ended_on:
        raise _refuse(*CHANGED)
    if cents > tenancy.rent_cents:
        raise ApiError("more_than_rent", "This is more than the rent.")
    _helped(tenancy, max(_day(actor, case), tenancy.starts_on), cents, until)
    _log("rent_help_changed", actor, case)


def visited(actor: Actor, follow_up_id: UUID, result: str, note: str) -> FollowUp:
    found = FollowUp.objects.filter(pk=follow_up_id, case__in=selectors.team_cases(actor))
    visit = found.select_related("case", "tenancy").first()
    if visit is None:
        raise Http404
    case = _lock(visit.case)
    visit.refresh_from_db()
    tenancy = visit.tenancy
    if visit.visited_on or tenancy.ended_on:
        raise _refuse(*CHANGED)
    day = _day(actor, case)
    if day < tenancy.starts_on:
        raise _refuse("not_yet", "The guest has not moved in yet.")
    visit.visited_on, visit.visited_by_id = day, UUID(actor.staff_id)
    visit.result, visit.note = result, note
    visit.save()
    if result == AtHome.MOVED_OUT:
        tenancy.ended_on = day
        tenancy.save(update_fields=["ended_on"])
        RentHelp.objects.filter(tenancy=tenancy, until__gt=day).update(until=day)
        FollowUp.objects.filter(tenancy=tenancy, visited_on=None).delete()
        _set_stage(case, Stage.PLAN_MADE)
        _log("moved_out", actor, case)
        return visit
    if visit.after == After.MONTH_6:
        _set_stage(case, Stage.STILL_HOME)
    _log("home_visited", actor, case)
    return visit
