"""Who may read a case. These tests came before the code that they protect."""

import json
import re
from datetime import timedelta
from uuid import uuid4

import pytest
from django.db import connection
from django.test import Client

from modules.access.api import Role, load_actor
from modules.access.models import AuditEvent
from modules.cases.models import Case, EmergencyAccess, Goal, Note, NoteVersion, Paper, Task
from modules.core import clock, rls
from testing import send, signed_in
from tests.test_every_role_every_endpoint import TABLE

SECRET = "An invented secret in a private note"
REASON = "The clinic is on the phone."


@pytest.fixture
def later(monkeypatch):
    def move(**time):
        moment = clock.now() + timedelta(**time)
        monkeypatch.setattr(clock, "now", lambda: moment)

    return move


@pytest.fixture
def case(world):
    """Rosa has a case with a note. One worker is in the team, the other is not."""

    class Rosa:
        worker = world.staff(Role.CASE_WORKER)
        team = signed_in(worker)
        stranger_user = world.staff(Role.CASE_WORKER)
        stranger = signed_in(stranger_user)
        manager = signed_in(world.staff(Role.SHELTER_MANAGER))
        bed = world.bed("2-02", kind="women")
        guest = world.stay("Rosa", bed)
        id = send(
            team,
            "POST",
            "cases",
            {
                "guest": guest.pk,
                "goals": [{"area": "papers", "text": "Get a card", "steps": [{"text": "Call"}]}],
            },
        ).json()["id"]
        note = send(team, "POST", f"cases/{id}/notes", {"text": SECRET}).json()["id"]

    return Rosa


def emergency(client, who="Rosa", reason=REASON):
    return send(client, "POST", "emergency-access", {"who": who, "reason": reason})


def logged(world, action):
    with rls.acting(load_actor(world.staff(Role.AUDITOR)).context()):
        return list(AuditEvent.objects.filter(action=action))


def every_address(case):
    """Every address about cases, with the real ids of this case."""
    with rls.system():
        task = Task.objects.get().pk
    for method, route in TABLE:
        if route.split("/")[0] not in {"cases", "tasks", "notes", "referrals", "papers"}:
            continue
        address = (
            route.replace("<str:case_ref>", case.id)
            .replace("<uuid:task_id>", str(task))
            .replace("<uuid:note_id>", case.note)
            .replace("<uuid:guest_id>", str(case.guest.pk))
        )
        address = re.sub(r"<uuid:\w+>", str(uuid4()), address)
        yield method, address


@pytest.mark.parametrize("role", [r for r in Role if r != Role.CASE_WORKER])
def test_no_other_role_gets_a_note_from_any_endpoint(world, case, role):
    client = signed_in(world.staff(role))
    here = [("GET", route.replace("<slug:slug>", "here")) for m, route in TABLE if m == "GET"]
    for method, address in [*here, *every_address(case)]:
        if "<" in address or address == "live":
            continue
        answer = client.get(f"/api/v1/{address}") if method == "GET" else None
        answer = answer or send(client, method, address, {"text": "x", "done": True})
        assert SECRET not in answer.content.decode()
        if (method, address) not in here:
            assert answer.status_code == 403, address


def test_an_unassigned_case_worker_gets_nothing_without_a_reason(case):
    for method, address in every_address(case):
        answer = send(case.stranger, method, address, {"text": "x", "done": True, "version": 1})
        text = answer.content.decode()
        assert SECRET not in text
        if case.id in address or case.note in address or "tasks" in address:
            assert answer.status_code == 404, address
    listed = case.stranger.get("/api/v1/cases").json()
    assert (listed["cases"], listed["without_plan"]) == ([], [])
    assert case.stranger.get("/api/v1/reminders").json()["reminders"] == []


@pytest.mark.parametrize("reason", ["", "   ", "ok"])
def test_a_reason_needs_words(case, reason):
    answer = emergency(case.stranger, reason=reason)
    assert (answer.status_code, list(answer.json()["fields"])) == (400, ["reason"])
    assert case.stranger.get(f"/api/v1/cases/{case.id}").status_code == 404


class TestEmergency:
    def test_it_opens_for_one_hour_and_only_for_reading(self, case, later):
        assert emergency(case.stranger).json()["case"] == case.id
        shown = case.stranger.get(f"/api/v1/cases/{case.id}").json()
        assert shown["notes"][0]["text"] == SECRET
        assert shown["reading_until"] is not None
        for method, address in every_address(case):
            if method != "GET" and address != "cases" and "close-access" not in address:
                body = {"text": "x", "done": True, "version": 1, "answer": "yes"}
                assert send(case.stranger, method, address, body).status_code == 404, address
        for part in ("papers", "referrals"):
            assert case.stranger.get(f"/api/v1/cases/{case.id}/{part}").status_code == 404
        later(minutes=59)
        assert case.stranger.get(f"/api/v1/cases/{case.id}").status_code == 200
        later(minutes=1)
        assert case.stranger.get(f"/api/v1/cases/{case.id}").status_code == 404

    def test_it_can_end_early(self, case):
        emergency(case.stranger)
        assert send(case.stranger, "POST", f"cases/{case.id}/close-access").status_code == 204
        assert case.stranger.get(f"/api/v1/cases/{case.id}").status_code == 404

    def test_the_manager_and_the_team_are_told_the_reason(self, world, case):
        outsider = signed_in(world.staff(Role.CASE_WORKER))
        emergency(case.stranger)
        for client in (case.manager, case.team):
            [notice] = client.get("/api/v1/case-notices").json()["notices"]
            assert (notice["guest"], notice["reason"]) == ("Rosa", REASON)
            assert SECRET not in json.dumps(notice)
        assert outsider.get("/api/v1/case-notices").json()["notices"] == []
        elsewhere = signed_in(world.staff(Role.SHELTER_MANAGER, site=world.there))
        assert elsewhere.get("/api/v1/case-notices").json()["notices"] == []
        path = f"case-notices/{notice['id']}/seen"
        assert send(case.manager, "POST", path).status_code == 204
        assert send(outsider, "POST", path).status_code == 404
        assert case.manager.get("/api/v1/case-notices").json()["notices"] == []
        assert len(case.team.get("/api/v1/case-notices").json()["notices"]) == 1

    def test_it_is_recorded_and_the_record_shows_it(self, world, case):
        emergency(case.stranger)
        [event] = logged(world, "case_opened_with_reason")
        assert (event.guest_id, event.reason) == (case.guest.pk, REASON)
        opened = case.team.get(f"/api/v1/cases/{case.id}").json()["opened_by"]
        assert opened[0]["how"] == "with_reason"

    def test_a_wrong_name_opens_nothing_and_is_recorded(self, world, case):
        assert emergency(case.stranger, who="Roza").json() == {"case": None, "found": 0}
        [event] = logged(world, "case_not_found")
        assert (event.guest_id, event.reason) == (None, REASON)

    def test_a_bed_number_works_and_two_equal_names_need_one(self, world, case):
        twin = world.stay("rosa", world.bed("2-03", kind="women"))
        send(case.team, "POST", "cases", {"guest": twin.pk, "goals": []})
        assert emergency(case.stranger).json() == {"case": None, "found": 2}
        assert emergency(case.stranger, who="2-02").json()["case"] == case.id

    def test_not_at_another_shelter(self, world, case):
        far = signed_in(world.staff(Role.CASE_WORKER, site=world.there))
        assert emergency(far).json() == {"case": None, "found": 0}


def test_leaving_the_team_or_the_role_ends_access(world, case):
    send(case.team, "POST", f"cases/{case.id}/team", {"staff": case.stranger_user.pk})
    assert case.stranger.get(f"/api/v1/cases/{case.id}").status_code == 200
    path = f"cases/{case.id}/team/{case.worker.pk}"
    assert send(case.stranger, "DELETE", path).status_code == 204
    assert case.team.get(f"/api/v1/cases/{case.id}").status_code == 404
    last = f"cases/{case.id}/team/{case.stranger_user.pk}"
    assert send(case.stranger, "DELETE", last).json()["code"] == "last_in_team"


class TestSecondLock:
    """The same rules in the database, without any help from the views."""

    def counts(self, user):
        with rls.acting(load_actor(user).context()):
            models = (Case, Goal, Task, Note, NoteVersion)
            return [model.objects.count() for model in models]

    def test_rows_are_visible_to_the_team_only(self, world, case):
        assert self.counts(case.worker) == [1, 1, 1, 1, 1]
        assert self.counts(case.stranger_user) == [0] * 5
        for role in Role:
            if role != Role.CASE_WORKER:
                assert self.counts(world.staff(role)) == [0] * 5

    def test_an_emergency_opens_rows_for_one_hour_but_not_papers(self, case, later):
        with rls.system():
            Paper.objects.create(
                case_id=case.id,
                kind="passport",
                content=b"x",
                content_type="image/png",
                size=1,
                added_by_id=case.worker.pk,
                added_at=clock.now(),
            )
        emergency(case.stranger)
        assert self.counts(case.stranger_user) == [1, 1, 1, 1, 1]
        with rls.acting(load_actor(case.stranger_user).context()):
            assert Paper.objects.count() == 0
            assert Task.objects.update(text="changed") == 0
        with rls.acting(load_actor(case.worker).context()):
            assert Paper.objects.count() == 1
        later(hours=1)
        assert self.counts(case.stranger_user) == [0] * 5

    def test_a_manager_sees_the_emergency_but_not_the_case(self, world, case):
        emergency(case.stranger)
        with rls.acting(load_actor(world.staff(Role.SHELTER_MANAGER)).context()):
            assert EmergencyAccess.objects.count() == 1
            assert Case.objects.count() == 0

    def test_nobody_changes_an_old_version(self, case):
        from django.db.utils import ProgrammingError

        with pytest.raises(ProgrammingError, match="permission denied"), rls.system():
            NoteVersion.objects.update(text="changed")
        connection.close_if_unusable_or_obsolete()


def test_a_visitor_gets_nothing(case):
    for method, address in every_address(case):
        assert send(Client(), method, address).status_code == 401
