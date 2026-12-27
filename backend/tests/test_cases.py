"""Plans, steps, notes, referrals, papers and reminders."""

from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command

from modules.access.api import Role, load_actor
from modules.access.models import AuditEvent
from modules.cases.models import Paper
from modules.core import clock, rls
from testing import send, signed_in

PNG = b"\x89PNG\r\n\x1a\n" + b"invented picture"


@pytest.fixture
def worker(world):
    return world.staff(Role.CASE_WORKER)


@pytest.fixture
def amira(worker):
    return signed_in(worker)


def logged(world, action):
    with rls.acting(load_actor(world.staff(Role.AUDITOR)).context()):
        return list(AuditEvent.objects.filter(action=action))


def goal(text="Get a card", area="papers", steps=()):
    return {"area": area, "text": text, "steps": list(steps)}


@pytest.fixture
def rosa(world, amira):
    guest = world.stay("Rosa", world.bed("2-02"))
    body = {"guest": guest.pk, "goals": [goal(steps=[{"text": "Call", "due": "2099-01-02"}])]}
    return send(amira, "POST", "cases", body).json()["id"]


def plan(client, case):
    return client.get(f"/api/v1/cases/{case}").json()


def change(client, case, goals, **more):
    now = plan(client, case)
    body = {"version": now["version"], "stage": now["stage"], "goals": goals, **more}
    return send(client, "PUT", f"cases/{case}", body)


class TestPlan:
    def test_starting_one_moves_the_guest_to_my_cases(self, world, amira):
        guest = world.stay("Kofi", world.bed("1-02"))
        [entry] = amira.get("/api/v1/cases").json()["without_plan"]
        assert (entry["name"], entry["bed"], entry["day"]) == ("Kofi", "1-02", 1)
        assert send(amira, "POST", "cases", {"guest": guest.pk, "goals": []}).status_code == 201
        listed = amira.get("/api/v1/cases").json()
        assert listed["without_plan"] == []
        assert [c["guest"] for c in listed["cases"]] == ["Kofi"]
        again = send(amira, "POST", "cases", {"guest": guest.pk, "goals": []})
        assert again.json()["code"] == "has_plan"

    def test_only_for_guests_who_stay_here(self, world, amira):
        waiting = world.guest("Sami")
        far = world.stay("Hidden", world.bed("9", site=world.there))
        for guest in (waiting, far):
            assert send(amira, "POST", "cases", {"guest": guest.pk}).status_code == 404
            assert amira.get(f"/api/v1/cases/start/{guest.pk}").status_code == 404
        assert amira.get("/api/v1/cases").json()["without_plan"] == []

    def test_days_count_from_arrival_also_after_moving_to_another_bed(self, world, amira, rosa):
        intake = signed_in(world.staff(Role.INTAKE_WORKER))
        before = plan(amira, rosa)["stay"]["since"]
        [stay] = world.allocations()
        with rls.system():
            from modules.beds.demo import DateTimeTZRange

            stay.period = DateTimeTZRange(stay.period.lower - timedelta(days=4), None)
            stay.save()
        send(intake, "POST", f"stays/{stay.pk}/move", {"bed": world.bed("2-03").pk})
        shown = plan(amira, rosa)
        assert (shown["stay"]["bed"], shown["day"]) == ("2-03", 5)
        assert shown["stay"]["since"] < before

    def test_steps_change_and_done_ones_stay(self, amira, rosa):
        [step] = plan(amira, rosa)["goals"][0]["steps"]
        assert send(amira, "PATCH", f"tasks/{step['id']}", {"done": True}).status_code == 200
        goals = [goal("New card", steps=[{"text": "Go there"}]), goal("A flat", "housing")]
        assert change(amira, rosa, goals, stage="home_found").status_code == 200
        shown = plan(amira, rosa)
        assert shown["stage"] == "home_found"
        assert [g["area"] for g in shown["goals"]] == ["papers", "housing"]
        assert [s["text"] for s in shown["goals"][0]["steps"]] == ["Call", "Go there"]
        [keep] = [s for s in shown["goals"][0]["steps"] if s["text"] == "Go there"]
        change(amira, rosa, [goal("New card", steps=[{"id": keep["id"], "text": "Go now"}])])
        assert [s["text"] for s in plan(amira, rosa)["goals"][0]["steps"]] == ["Call", "Go now"]
        assert plan(amira, rosa)["goals"][0]["steps"][1]["id"] == keep["id"]

    def test_two_people_changing_the_plan_do_not_overwrite_each_other(self, amira, rosa):
        old = plan(amira, rosa)
        assert change(amira, rosa, [goal("First")]).status_code == 200
        body = {"version": old["version"], "stage": old["stage"], "goals": [goal("Second")]}
        answer = send(amira, "PUT", f"cases/{rosa}", body)
        assert (answer.status_code, answer.json()["code"]) == (409, "changed_meanwhile")
        assert plan(amira, rosa)["goals"][0]["text"] == "First"

    def test_saving_again_after_a_lost_answer_is_not_a_conflict(self, amira, rosa):
        body = {"version": plan(amira, rosa)["version"], "stage": "plan_made", "goals": []}
        for _ in range(2):
            assert send(amira, "PUT", f"cases/{rosa}", body, key="k").status_code == 200
        assert plan(amira, rosa)["version"] == body["version"] + 1

    def test_a_step_without_a_goal_is_refused(self, amira, rosa):
        assert change(amira, rosa, [goal("", steps=[{"text": "Go"}])]).status_code == 400

    def test_a_step_of_another_case_cannot_be_taken(self, world, amira, rosa):
        [step] = plan(amira, rosa)["goals"][0]["steps"]
        other = world.stay("Kofi", world.bed("1-02"))
        case = send(amira, "POST", "cases", {"guest": other.pk}).json()["id"]
        answer = change(amira, case, [goal(steps=[{"id": step["id"], "text": "Mine"}])])
        assert answer.status_code == 409
        assert plan(amira, rosa)["goals"][0]["steps"][0]["text"] == "Call"

    def test_only_case_workers_of_the_shelter_join(self, world, amira, rosa):
        for user in (
            world.staff(Role.INTAKE_WORKER),
            world.staff(Role.CASE_WORKER, site=world.there),
        ):
            answer = send(amira, "POST", f"cases/{rosa}/team", {"staff": user.pk})
            assert answer.status_code == 404

    def test_a_merge_keeps_both_cases(self, world, amira, rosa):
        from modules.guests.api import merge

        other = world.guest("Rosi")
        with rls.system():
            from modules.cases.models import Case

            kept = Case.objects.get().guest_id
            merge(kept_id=other.pk, merged_id=kept, site_id=world.here.pk, staff_id=None)
        assert plan(amira, rosa)["guest"] == "Rosa"


class TestNotes:
    def test_older_versions_are_kept(self, amira, rosa):
        note = send(amira, "POST", f"cases/{rosa}/notes", {"text": "One"}).json()["id"]
        answer = send(amira, "PUT", f"notes/{note}", {"text": "Two", "version": 1})
        assert answer.status_code == 200
        shown = amira.get(f"/api/v1/notes/{note}").json()
        assert (shown["text"], [v["text"] for v in shown["older"]]) == ("Two", ["One"])
        late = send(amira, "PUT", f"notes/{note}", {"text": "Three", "version": 1})
        assert late.json()["code"] == "changed_meanwhile"

    def test_only_the_writer_changes_a_note(self, world, amira, rosa):
        jonas = world.staff(Role.CASE_WORKER)
        send(amira, "POST", f"cases/{rosa}/team", {"staff": jonas.pk})
        note = send(amira, "POST", f"cases/{rosa}/notes", {"text": "One"}).json()["id"]
        jonas = signed_in(jonas)
        assert jonas.get(f"/api/v1/notes/{note}").json()["mine"] is False
        answer = send(jonas, "PUT", f"notes/{note}", {"text": "Two", "version": 1})
        assert answer.json()["code"] == "not_your_note"

    def test_sending_twice_saves_once(self, amira, rosa):
        for _ in range(2):
            send(amira, "POST", f"cases/{rosa}/notes", {"text": "One"}, key="same")
        assert len(plan(amira, rosa)["notes"]) == 1

    def test_the_answer_kept_for_repeats_has_no_text(self, amira, rosa):
        from modules.core.models import AnsweredRequest

        send(amira, "POST", f"cases/{rosa}/notes", {"text": "Very private"})
        with rls.system():
            assert "Very private" not in str(list(AnsweredRequest.objects.values_list("body")))


class TestReferrals:
    def body(self, **more):
        return {"to": "Clinic", "area": "health", "text": "A cough", "agreed": True, **more}

    def test_needs_the_agreement_of_the_guest(self, amira, rosa):
        for body in (self.body(agreed=False), {**self.body(), "agreed": None}):
            answer = send(amira, "POST", f"cases/{rosa}/referrals", body)
            assert (answer.status_code, list(answer.json()["fields"])) == (400, ["agreed"])

    def test_reminds_until_there_is_an_answer(self, amira, rosa):
        body = self.body(remind_on="2099-01-01")
        made = send(amira, "POST", f"cases/{rosa}/referrals", body).json()["id"]
        shown = amira.get("/api/v1/reminders").json()["reminders"]
        assert [r["kind"] for r in shown] == ["referral", "step"]
        assert send(amira, "PATCH", f"referrals/{made}", {"answer": "yes"}).status_code == 200
        shown = amira.get("/api/v1/reminders").json()["reminders"]
        assert [r["kind"] for r in shown] == ["step"]


class TestPapers:
    def add(self, client, case, content=PNG, **more):
        data = {"kind": "passport", "agreed": "true", "file": SimpleUploadedFile("a", content)}
        return client.post(
            f"/api/v1/cases/{case}/papers", {**data, **more}, headers={"idempotency-key": "k"}
        )

    def test_the_public_demo_takes_no_files(self, amira, rosa, settings):
        settings.DEMO_MODE, settings.DEMO_CLOCK = True, "running"
        assert self.add(amira, rosa).status_code == 403
        settings.DEMO_CLOCK = "frozen"
        assert self.add(amira, rosa).status_code == 201

    def test_the_database_never_holds_the_picture_itself(self, world, amira, rosa, settings):
        from cryptography.fernet import Fernet

        paper = self.add(amira, rosa).json()["id"]
        with rls.system():
            stored = bytes(Paper.objects.get().content)
        assert b"invented picture" not in stored
        assert Fernet(settings.PAPERS_KEY).decrypt(stored) == PNG
        assert settings.PAPERS_KEY != settings.TWO_STEP_KEY
        answer = amira.get(f"/api/v1/papers/{paper}")
        assert (answer.content, answer["Content-Type"]) == (PNG, "image/png")
        assert "no-store" in answer["Cache-Control"]
        policy = answer["Content-Security-Policy"]
        assert "default-src 'none'" in policy and "sandbox" in policy
        assert len(logged(world, "paper_opened")) == 1

    @pytest.mark.parametrize("content", [b"<html><script>", b"", PNG + b"x" * (10 * 1024 * 1024)])
    def test_only_small_pictures_and_pdf(self, amira, rosa, content):
        assert self.add(amira, rosa, content).status_code == 400

    def test_needs_agreement(self, amira, rosa):
        assert self.add(amira, rosa, agreed="false").status_code == 400

    def test_deleting_really_deletes(self, world, amira, rosa):
        paper = self.add(amira, rosa).json()["id"]
        assert send(amira, "DELETE", f"papers/{paper}").status_code == 204
        with rls.system():
            assert Paper.objects.count() == 0
        assert len(logged(world, "paper_deleted")) == 1


def test_arrival_steps_say_which_one(world):
    dana, emil = signed_in(world.staff(Role.INTAKE_WORKER)), world.guest("Emil")
    body = {"site": "here", "direction": "in", "step": "bed_shown", "done": True}
    send(dana, "PATCH", f"arrivals/{emil.pk}/steps", body)
    assert [event.reason for event in logged(world, "step_done")] == ["bed_shown"]


def test_the_demo_shows_the_design(client, db, settings):
    settings.DEMO_MODE, settings.DEMO_CLOCK = True, "frozen"
    for _ in range(2):  # Resetting twice must not repeat anything.
        call_command("seed_demo")
    client.post("/api/v1/demo/login", {"persona": "amira"}, content_type="application/json")
    for _ in range(2):  # Opening it does not change what it shows.
        shown = client.get("/api/v1/cases/rosa").json()
        assert (shown["guest"], shown["day"], shown["stay"]["bed"]) == ("Rosa", 5, "2-02")
        assert [(o["name"], o["how"]) for o in shown["opened_by"]] == [
            ("Amira S.", "team"),
            ("Dana K.", "bed_details"),
        ]
        assert shown["opened_by"][0]["at"] == "2026-12-25T17:12:00Z"
    assert len(shown["goals"]) == 5
    assert [n["by"] for n in shown["notes"]] == ["Amira", "Jonas"]
    settings.DEMO_MODE = False
    client.logout()


def test_the_name_in_the_address_works_only_in_the_demo(world, amira, rosa):
    assert amira.get("/api/v1/cases/rosa").status_code == 404
    assert clock.now()
