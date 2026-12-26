"""Arrivals and departures: steps that another worker can continue, and an honest list."""

from datetime import timedelta

import pytest
from django.core.management import call_command

from modules.access.api import Role, load_actor
from modules.access.models import AuditEvent
from modules.beds.models import Allocation, Checklist, WaitlistEntry
from modules.core import clock, rls
from modules.guests.models import Household
from testing import send, signed_in


@pytest.fixture
def dana(world):
    return signed_in(world.staff(Role.INTAKE_WORKER))


@pytest.fixture
def helena(world):
    return signed_in(world.staff(Role.SHELTER_MANAGER))


@pytest.fixture
def later(monkeypatch):
    def move(**time):
        moment = clock.now() + timedelta(**time)
        monkeypatch.setattr(clock, "now", lambda: moment)

    return move


def arrivals(client, stay=None, site="here"):
    more = f"?stay={stay}" if stay else ""
    return client.get(f"/api/v1/sites/{site}/arrivals{more}")


def coming(client):
    return arrivals(client).json()["check_in"]


def names(entries):
    return [entry["who"]["name"] for entry in entries]


def hold(client, bed, guest, **more):
    answer = send(client, "POST", "bed-holds", {"bed": bed.pk, "guest": guest.pk, **more})
    assert answer.status_code == 201, answer.content
    return answer.json()["id"]


def stay(client, bed, guest):
    return send(client, "POST", "stays", {"hold": hold(client, bed, guest)}).json()["id"]


def tick(client, guest, step, done=True, direction="in"):
    body = {"site": "here", "direction": direction, "step": step, "done": done}
    return send(client, "PATCH", f"arrivals/{guest.pk}/steps", body)


def logged(world, action):
    with rls.acting(load_actor(world.staff(Role.AUDITOR)).context()):
        return list(AuditEvent.objects.filter(action=action))


class TestSteps:
    def test_another_worker_continues(self, world, dana, helena):
        emil = world.guest("Emil")
        hold(dana, world.bed(), emil)
        assert tick(dana, emil, "bed_shown").json() == {"steps": ["bed_shown"]}
        tick(helena, emil, "food_needs_asked")
        assert coming(dana)[0]["steps"] == ["bed_shown", "food_needs_asked"]
        tick(helena, emil, "bed_shown", done=False)
        assert coming(dana)[0]["steps"] == ["food_needs_asked"]

    def test_ticking_twice_is_harmless(self, world, dana):
        emil = world.guest("Emil")
        for _ in range(2):
            assert tick(dana, emil, "bed_shown").json() == {"steps": ["bed_shown"]}

    def test_a_step_belongs_to_its_list(self, world, dana):
        emil = world.guest("Emil")
        assert tick(dana, emil, "locker_key_returned").status_code == 400
        assert tick(dana, emil, "bed_shown", direction="out").status_code == 400

    def test_a_guest_of_another_shelter_does_not_exist(self, world, dana):
        hidden = world.guest("Hidden", site=world.there)
        assert tick(dana, hidden, "bed_shown").status_code == 404

    def test_another_bed_empties_the_steps_about_the_bed(self, world, dana):
        emil = world.guest("Emil")
        held = hold(dana, world.bed("1"), emil)
        for step in ("bed_shown", "locker_key_given", "house_rules_explained"):
            tick(dana, emil, step)
        send(dana, "POST", f"bed-holds/{held}/move", {"bed": world.bed("2").pk})
        [entry] = coming(dana)
        assert (entry["bed"]["label"], entry["steps"]) == ("2", ["house_rules_explained"])

    def test_the_next_visit_starts_empty(self, world, dana):
        emil, bed = world.guest("Emil"), world.bed()
        held = hold(dana, bed, emil)
        tick(dana, emil, "house_rules_explained")
        stays = send(dana, "POST", "stays", {"hold": held}).json()["id"]
        tick(dana, emil, "belongings_collected", direction="out")
        send(dana, "POST", f"stays/{stays}/check-out", {"destination": "not_said"})
        send(dana, "POST", f"beds/{bed.pk}/ready")
        hold(dana, bed, emil)
        assert coming(dana)[0]["steps"] == []

    def test_steps_of_someone_who_never_came_are_forgotten(self, world, dana, later):
        emil = world.guest("Emil")
        tick(dana, emil, "house_rules_explained")
        later(days=2)
        hold(dana, world.bed(), emil)
        assert coming(dana)[0]["steps"] == []

    def test_a_merge_with_steps_on_both_records_works(self, world, dana):
        from modules.guests.api import merge

        one, two = world.guest("Samy"), world.guest("Sami")
        tick(dana, one, "bed_shown")
        tick(dana, two, "food_needs_asked")
        with rls.system():
            merge(kept_id=one.pk, merged_id=two.pk, site_id=world.here.pk, staff_id=None)
        hold(dana, world.bed(), one)
        assert coming(dana)[0]["steps"] == ["food_needs_asked"]  # The bed is new.
        assert tick(dana, one, "food_needs_asked", done=False).json() == {"steps": []}

    def test_a_household_has_steps_too(self, world, dana):
        with rls.system():
            family = Household.objects.create(organisation=world.ours, name="The Quills", adults=2)
            WaitlistEntry.objects.create(site=world.here, household=family, fits=["family"])
        bed = world.bed("4", kind="family")
        send(dana, "POST", "bed-holds", {"bed": bed.pk, "household": family.pk})
        assert tick(dana, family, "bed_shown").status_code == 200
        [entry] = coming(dana)
        assert (entry["who"]["name"], entry["steps"]) == ("The Quills", ["bed_shown"])

    def test_every_change_is_logged(self, world, dana):
        emil = world.guest("Emil")
        tick(dana, emil, "bed_shown")
        tick(dana, emil, "bed_shown", done=False)
        for action in ("step_done", "step_undone"):
            assert [event.guest_id for event in logged(world, action)] == [emil.pk]


class TestWhoArrives:
    def test_held_beds_first_ending_first_then_expected(self, world, dana, later):
        van, joel = world.guest("Van"), world.guest("Joel")
        with rls.system():
            WaitlistEntry.objects.filter(guest=van).update(
                coming_by_van=True, expected_at=clock.now() + timedelta(minutes=30)
            )
        hold(dana, world.bed("1"), world.guest("First"))
        later(minutes=2)
        hold(dana, world.bed("2"), world.guest("Second"))
        entries = coming(dana)
        assert names(entries) == ["First", "Second", "Van"]
        assert joel.nickname not in names(entries)
        assert [entry["by_van"] for entry in entries] == [False, False, True]
        assert (entries[2]["bed"], entries[2]["hold"]) == (None, None)

    def test_after_the_hold_ends_the_guest_stays_on_the_list(self, world, dana, later):
        emil, bed = world.guest("Emil"), world.bed()
        held = hold(dana, bed, emil)
        later(minutes=16)
        [entry] = coming(dana)
        assert (entry["hold_ended"], entry["bed"]["label"]) == (True, "1-01")
        assert send(dana, "POST", "stays", {"hold": held}).status_code == 201
        assert coming(dana) == []

    def test_if_someone_took_the_bed_it_is_not_shown_as_theirs(self, world, dana, later):
        emil, bed = world.guest("Emil"), world.bed()
        held = hold(dana, bed, emil)
        later(minutes=16)
        hold(dana, bed, world.guest("Joel"))
        entry = next(item for item in coming(dana) if item["who"]["name"] == "Emil")
        assert (entry["hold_ended"], entry["bed"], entry["hold"]) == (True, None, held)
        assert send(dana, "POST", "stays", {"hold": held}).json()["code"] == "bed_taken"
        answer = send(dana, "POST", f"bed-holds/{held}/move", {"bed": world.bed("2").pk})
        assert answer.status_code == 201
        entry = next(item for item in coming(dana) if item["who"]["name"] == "Emil")
        assert (entry["hold_ended"], entry["bed"]["label"]) == (False, "2")

    def test_released_and_old_holds_are_gone(self, world, dana, later):
        held = hold(dana, world.bed("1"), world.guest("Emil"))
        send(dana, "DELETE", f"bed-holds/{held}")
        assert coming(dana) == []
        hold(dana, world.bed("2"), world.guest("Wren"))
        later(hours=13)
        assert coming(dana) == []

    def test_a_bed_at_another_shelter_ends_the_wait_here(self, world, dana, later):
        emil = world.guest("Emil")
        hold(dana, world.bed("1"), emil)
        later(minutes=16)
        with rls.system():
            from modules.beds.demo import DateTimeTZRange

            Allocation.objects.create(
                bed=world.bed("9", site=world.there),
                guest=emil,
                kind="stay",
                period=DateTimeTZRange(clock.now(), None),
            )
        assert coming(dana) == []

    def test_only_the_own_shelter(self, world, dana):
        for site in ("there", "elsewhere"):
            assert arrivals(dana, site=site).status_code == 404


class TestLeaving:
    def test_only_planned_ones_and_the_one_asked_for(self, world, dana):
        jory, kofi = world.guest("Jory"), world.guest("Kofi")
        planned, unplanned = stay(dana, world.bed("1"), jory), stay(dana, world.bed("2"), kofi)
        with rls.system():
            Allocation.objects.filter(pk=planned).update(
                leaves_on=clock.now().date(), going_to="own_home"
            )
        out = arrivals(dana).json()["check_out"]
        assert [(e["who"]["name"], e["going_to"]) for e in out] == [("Jory", "own_home")]
        out = arrivals(dana, stay=unplanned).json()["check_out"]
        assert [(e["who"]["name"], e["leaves_on"] is None) for e in out] == [
            ("Jory", False),
            ("Kofi", True),
        ]

    def test_a_stay_at_another_shelter_cannot_be_asked_for(self, world, dana):
        rosa = world.guest("Rosa", site=world.there)
        with rls.system():
            from modules.beds.demo import DateTimeTZRange

            hidden = Allocation.objects.create(
                bed=world.bed("9", site=world.there),
                guest=rosa,
                kind="stay",
                period=DateTimeTZRange(clock.now(), None),
            )
        assert arrivals(dana, stay=hidden.pk).json()["check_out"] == []
        assert arrivals(dana, stay="nonsense").status_code == 400

    def test_check_out_needs_an_answer_and_accepts_prefers_not_to_say(self, world, dana):
        kofi, bed = world.guest("Kofi"), world.bed()
        stays = stay(dana, bed, kofi)
        for body in ({}, {"destination": ""}, {"destination": "nonsense"}):
            answer = send(dana, "POST", f"stays/{stays}/check-out", body)
            assert (answer.status_code, list(answer.json()["fields"])) == (400, ["destination"])
        body = {"destination": "not_said"}
        assert send(dana, "POST", f"stays/{stays}/check-out", body).status_code == 200
        [ended] = world.allocations()
        assert ended.going_to == "not_said"
        shown = dana.get("/api/v1/sites/here/board").json()["rooms"][0]["beds"][0]
        assert shown["status"] == "cleaning"

    def test_the_first_answer_stays(self, world, dana):
        stays = stay(dana, world.bed(), world.guest("Kofi"))
        for destination in ("hospital", "own_home"):
            send(dana, "POST", f"stays/{stays}/check-out", {"destination": destination})
        assert world.allocations()[0].going_to == "hospital"

    def test_a_plan_moves_along_to_another_bed(self, world, dana):
        jory = world.guest("Jory")
        stays = stay(dana, world.bed("1"), jory)
        with rls.system():
            Allocation.objects.filter(pk=stays).update(
                leaves_on=clock.now().date(), going_to="own_home"
            )
        for step in ("belongings_collected", "locker_key_returned"):
            tick(dana, jory, step, direction="out")
        send(dana, "POST", f"stays/{stays}/move", {"bed": world.bed("2").pk})
        [entry] = arrivals(dana).json()["check_out"]
        assert (entry["bed"]["label"], entry["going_to"]) == ("2", "own_home")
        assert entry["steps"] == ["belongings_collected"]


class TestAnotherBed:
    def ask(self, client, guest, site="here"):
        return client.get(f"/api/v1/sites/{site}/bed-suggestions/{guest.pk}")

    def test_suggestions_have_reasons_and_leave_out_the_bed_they_have(self, world, dana):
        emil = world.guest("Emil")
        hold(dana, world.bed("1"), emil)
        world.bed("2"), world.bed("3", state="cleaning"), world.bed("4", kind="women")
        found = self.ask(dana, emil).json()["suggestions"]
        assert [item["beds"][0]["label"] for item in found] == ["2", "3"]
        assert found[1]["bad"][0]["code"] == "cleaning"

    def test_after_the_hold_ended_too(self, world, dana, later):
        emil = world.guest("Emil")
        hold(dana, world.bed("1"), emil)
        world.bed("2")
        later(minutes=16)
        found = self.ask(dana, emil).json()["suggestions"]
        assert [item["beds"][0]["label"] for item in found] == ["2"]

    def test_not_for_guests_of_other_shelters(self, world, dana):
        hidden = world.guest("Hidden", site=world.there)
        assert self.ask(dana, hidden).status_code == 404
        assert self.ask(dana, hidden, site="there").status_code == 404

    @pytest.mark.parametrize("first_time", [True, False])
    def test_why_not_the_first_suggestion_is_recorded(self, world, dana, first_time):
        emil, beds = world.guest("Emil"), [world.bed(str(n)) for n in range(3)]
        path, body = "bed-holds", {"bed": beds[2].pk, "guest": emil.pk}
        if not first_time:
            path, body = f"bed-holds/{hold(dana, beds[0], emil)}/move", {"bed": beds[2].pk}
        body["first_suggestion"] = beds[1].pk
        answer = send(dana, "POST", path, body)
        assert (answer.status_code, list(answer.json()["fields"])) == (400, ["why_not_first"])
        body["why_not_first"] = "Near a friend"
        assert send(dana, "POST", path, body).status_code == 201
        assert [e.reason for e in logged(world, "suggestion_not_followed")] == ["Near a friend"]


def test_the_demo_shows_the_design(client, db, settings):
    settings.DEMO_MODE, settings.DEMO_CLOCK = True, "frozen"
    call_command("seed_demo")
    client.post("/api/v1/demo/login", {"persona": "dana"}, content_type="application/json")
    shown = client.get("/api/v1/sites/harbour-street/arrivals").json()
    assert [(e["who"]["name"], e["steps"], e["by_van"]) for e in shown["check_in"]] == [
        ("Emil", ["bed_shown", "locker_key_given"], False),
        ("Wren", [], False),
        ("Emre", [], True),
    ]
    assert shown["check_in"][2]["expected_at"] == "2026-12-25T19:10:00Z"
    assert [(e["who"]["name"], e["going_to"]) for e in shown["check_out"]] == [
        ("Jory", "own_home"),
        ("Ada", "family_or_friends"),
    ]


@pytest.mark.parametrize("role", [Role.KITCHEN_LEAD, Role.OUTREACH_WORKER, Role.CASE_WORKER])
def test_the_database_shows_steps_to_nobody_else(world, dana, role):
    tick(dana, world.guest(), "bed_shown")
    with rls.acting(load_actor(world.staff(role)).context()):
        assert Checklist.objects.count() == 0
    with rls.acting(load_actor(world.staff(Role.INTAKE_WORKER, site=world.there)).context()):
        assert Checklist.objects.count() == 0


class TestTwoWorkersAtOnce:
    def test_the_second_check_in_after_the_hold_ended_hears_the_truth(self, world, dana, later):
        held = hold(dana, world.bed(), world.guest("Emil"))
        later(minutes=16)
        assert send(dana, "POST", "stays", {"hold": held}).status_code == 201
        assert send(dana, "POST", "stays", {"hold": held}).json()["code"] == "already_checked_in"

    @pytest.mark.parametrize("direction", ["in", "out"])
    def test_a_tick_that_arrives_late_does_not_count_next_time(self, world, dana, direction):
        kofi, bed = world.guest("Kofi"), world.bed()
        stays = stay(dana, bed, kofi)
        send(dana, "POST", f"stays/{stays}/check-out", {"destination": "not_said"})
        late = "house_rules_explained" if direction == "in" else "belongings_collected"
        tick(dana, kofi, late, direction=direction)
        send(dana, "POST", f"beds/{bed.pk}/ready")
        again = stay(dana, bed, kofi)
        [entry] = arrivals(dana, stay=again).json()["check_out"]
        assert entry["steps"] == []
        send(dana, "POST", f"stays/{again}/check-out", {"destination": "not_said"})
        send(dana, "POST", f"beds/{bed.pk}/ready")
        hold(dana, bed, kofi)
        assert coming(dana)[0]["steps"] == []
