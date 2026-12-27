"""Homes, applications, moving in, rent help and visits afterwards."""

from datetime import date, timedelta

import pytest
from django.db import DatabaseError, transaction

from modules.access.api import Role, load_actor
from modules.cases.models import Application, Case, FollowUp, Home, RentHelp, Tenancy
from modules.core import clock, rls
from testing import send, signed_in

HOME = {
    "address": "Mill Lane 4", "people": 1, "floor": 0, "step_free": True, "heating": True,
    "rent_cents": 48_000, "free_from": "2027-01-04", "landlord": "Mill Lane Housing Association",
}  # fmt: skip


@pytest.fixture
def worker(world):
    return world.staff(Role.CASE_WORKER)


@pytest.fixture
def amira(worker):
    return signed_in(worker)


@pytest.fixture
def other(world):
    """A case worker of the same shelter, in another case team."""
    return signed_in(world.staff(Role.CASE_WORKER))


@pytest.fixture
def home(amira):
    return send(amira, "POST", "homes", HOME).json()["id"]


def case_of(world, client, name, bed):
    guest = world.stay(name, world.bed(bed))
    return send(client, "POST", "cases", {"guest": guest.pk, "goals": []}).json()["id"]


@pytest.fixture
def rosa(world, amira):
    return case_of(world, amira, "Rosa", "2-02")


def show(client, home):
    return client.get(f"/api/v1/homes/{home}").json()


def plan(client, case):
    return client.get(f"/api/v1/cases/{case}").json()


def visit(client, home, case, day="2027-01-05"):
    body = {"case": case, "day": day, "step": "Visit Mill Lane 4"}
    return send(client, "POST", f"homes/{home}/applications", body)


def moving(**more):
    today = clock.now().date()
    return {
        "starts_on": today, "rent_cents": 48_000, "help_cents": 18_000,
        "help_until": today + timedelta(days=170), "bedding": True, "cooking": True,
        "contact": False, **more,
    }  # fmt: skip


def accepted(client, home, case):
    ref = visit(client, home, case).json()["id"]
    send(client, "POST", f"applications/{ref}/sent")
    assert send(client, "POST", f"applications/{ref}/answer", {"yes": True}).status_code == 200
    return ref


def moved_in(client, home, case, **more):
    ref = accepted(client, home, case)
    return send(client, "POST", f"applications/{ref}/tenancy", moving(**more)).json()["id"]


class TestMovingIn:
    def test_only_from_an_accepted_application(self, amira, home, rosa):
        ref = visit(amira, home, rosa).json()["id"]
        path = f"applications/{ref}/tenancy"
        for step, answer in (("sent", None), ("answer", {"yes": False}), (None, None)):
            refused = send(amira, "POST", path, moving())
            assert (refused.status_code, refused.json()["code"]) == (409, "not_accepted")
            if step:
                assert send(amira, "POST", f"applications/{ref}/{step}", answer).status_code == 200
        with rls.system():
            assert not Tenancy.objects.exists()

    def test_the_database_refuses_it_too(self, amira, home, rosa):
        """Whatever the code asks, and also for the system."""
        ref = visit(amira, home, rosa).json()["id"]
        with rls.system():
            row = Application.objects.get(pk=ref)
            values = {"case_id": rosa, "home_id": home, "starts_on": clock.now().date()}
            with pytest.raises(DatabaseError, match="accepted"), transaction.atomic():
                Tenancy.objects.create(application=row, rent_cents=1, **values)
            row.answer = "yes"
            row.save()
            tenancy = Tenancy.objects.create(application=row, rent_cents=1, **values)
            row.answer = "no"
            with pytest.raises(DatabaseError, match="accepted"), transaction.atomic():
                row.save()
            assert Tenancy.objects.get(pk=tenancy.pk).application.answer == "yes"

    def test_the_way_home_shows_real_progress(self, amira, home, rosa):
        ref = visit(amira, home, rosa).json()["id"]
        assert plan(amira, rosa)["stage"] == "plan_made"
        send(amira, "POST", f"applications/{ref}/sent")
        assert plan(amira, rosa)["stage"] == "home_found"
        send(amira, "POST", f"applications/{ref}/answer", {"yes": True})
        assert plan(amira, rosa)["stage"] == "application_accepted"
        send(amira, "POST", f"applications/{ref}/tenancy", moving())
        assert plan(amira, rosa)["stage"] == "moved_in"

    def test_a_day_in_the_future_does_not_count_as_moved_in(self, amira, home, rosa):
        soon = clock.now().date() + timedelta(days=14)
        until = soon + timedelta(days=100)
        tenancy = moved_in(amira, home, rosa, starts_on=soon, help_until=until)
        shown = plan(amira, rosa)
        assert shown["stage"] == "application_accepted"
        # Saving the plan sends the shown stage back. It must not undo the move.
        body = {"version": shown["version"], "stage": shown["stage"], "goals": []}
        assert send(amira, "PUT", f"cases/{rosa}", body).status_code == 200
        with rls.system():
            assert Case.objects.get(pk=rosa).stage == "moved_in"
        [first, *_] = amira.get(f"/api/v1/tenancies/{tenancy}").json()["visits"]
        early = send(amira, "POST", f"follow-ups/{first['id']}", {"result": "home"})
        assert early.json()["code"] == "not_yet"

    def test_a_home_has_one_household(self, world, amira, other, home, rosa):
        """The second yes for the same home is refused, also if both arrive together."""
        kofi = case_of(world, other, "Kofi", "1-02")
        second = accepted(other, home, kofi)
        moved_in(amira, home, rosa)
        late = send(other, "POST", f"applications/{second}/tenancy", moving())
        assert (late.status_code, late.json()["code"]) == (409, "home_taken")
        assert amira.get("/api/v1/homes").json()["homes"] == []

    @pytest.mark.parametrize(
        "wrong",
        [
            {"help_cents": 48_001},
            {"help_until": None},
            {"help_until": date(2020, 1, 1)},
            {"starts_on": date(2020, 1, 1)},
            {"rent_cents": 0},
        ],
    )
    def test_numbers_that_cannot_be(self, amira, home, rosa, wrong):
        ref = accepted(amira, home, rosa)
        answer = send(amira, "POST", f"applications/{ref}/tenancy", moving(**wrong))
        assert answer.status_code == 400


class TestPrivacy:
    def test_another_team_is_a_number(self, world, amira, other, home, rosa):
        kofi = case_of(world, other, "Kofi", "1-02")
        ref = visit(other, home, kofi).json()["id"]
        send(other, "POST", f"applications/{ref}/sent")
        shown = amira.get(f"/api/v1/homes/{home}")
        assert [one["sent_on"] for one in shown.json()["others"]] == [str(clock.now().date())]
        assert shown.json()["applications"] == []
        for secret in ("Kofi", kofi, ref):
            assert secret not in shown.content.decode()
            assert secret not in amira.get("/api/v1/homes").content.decode()

    def test_only_the_team_touches_it(self, world, amira, other, home, rosa):
        ref = visit(amira, home, rosa).json()["id"]
        assert visit(other, home, rosa).status_code == 404
        for path, body in (("sent", None), ("answer", {"yes": True}), ("stop", None)):
            assert send(other, "POST", f"applications/{ref}/{path}", body).status_code == 404
        assert send(other, "POST", f"applications/{ref}/tenancy", moving()).status_code == 404
        send(amira, "POST", f"applications/{ref}/sent")
        send(amira, "POST", f"applications/{ref}/answer", {"yes": True})
        done = send(amira, "POST", f"applications/{ref}/tenancy", moving()).json()["id"]
        follow = amira.get(f"/api/v1/tenancies/{done}").json()["visits"][0]["id"]
        assert other.get(f"/api/v1/tenancies/{done}").status_code == 404
        help_body = {"cents": 1, "until": "2099-01-01"}
        assert send(other, "PUT", f"tenancies/{done}/rent-help", help_body).status_code == 404
        assert send(other, "POST", f"follow-ups/{follow}", {"result": "home"}).status_code == 404

    def test_the_database_hides_it_too(self, world, amira, worker, home, rosa):
        moved_in(amira, home, rosa)
        counts = {}
        for name, user in {
            "team": worker,
            "colleague": world.staff(Role.CASE_WORKER),
            "manager": world.staff(Role.SHELTER_MANAGER),
            "theirs": world.staff(
                Role.CASE_WORKER, organisation=world.theirs, site=world.elsewhere
            ),
        }.items():
            with rls.acting(load_actor(user).context()):
                kinds = (Home, Application, Tenancy, FollowUp)
                counts[name] = [kind.objects.count() for kind in kinds]
        assert counts == {
            "team": [1, 1, 1, 4],
            "colleague": [1, 0, 0, 0],
            "manager": [0, 0, 0, 0],
            "theirs": [0, 0, 0, 0],
        }

    def test_another_organisation_sees_no_home(self, world, home):
        theirs = world.staff(Role.CASE_WORKER, organisation=world.theirs, site=world.elsewhere)
        client = signed_in(theirs)
        assert client.get("/api/v1/homes").json()["homes"] == []
        assert client.get(f"/api/v1/homes/{home}").status_code == 404
        assert send(client, "PUT", f"homes/{home}", {**HOME, "gone": True}).status_code == 404


class TestVisitsBefore:
    def test_a_visit_is_a_step_of_the_plan(self, amira, home, rosa):
        visit(amira, home, rosa)
        [goal] = plan(amira, rosa)["goals"]
        [step] = goal["steps"]
        assert (goal["area"], step["text"], step["due"]) == (
            *("housing", "Visit Mill Lane 4", "2027-01-05"),
        )
        assert step["home"] is True
        [reminder] = amira.get("/api/v1/reminders").json()["reminders"]
        assert reminder["text"] == "Visit Mill Lane 4"
        send(amira, "PATCH", f"tasks/{step['id']}", {"done": True})
        [mine] = show(amira, home)["applications"]
        assert (mine["visit_on"], mine["visited_on"]) == ("2027-01-05", str(clock.now().date()))

    def test_once_at_a_time(self, amira, home, rosa):
        ref = visit(amira, home, rosa).json()["id"]
        assert visit(amira, home, rosa).json()["code"] == "applies_already"
        assert show(amira, home)["guests"] == []
        send(amira, "POST", f"applications/{ref}/stop")
        assert plan(amira, rosa)["goals"] == [], "an open visit goes with it"
        assert visit(amira, home, rosa).status_code == 201

    def test_a_home_that_is_gone_leaves_the_list(self, amira, home, rosa):
        visit(amira, home, rosa)
        assert send(amira, "PUT", f"homes/{home}", {**HOME, "gone": True}).status_code == 200
        assert amira.get("/api/v1/homes").json()["homes"] == []


class TestAtHome:
    def test_four_visits_and_the_last_one_means_still_home(self, amira, home, rosa):
        tenancy = moved_in(amira, home, rosa)
        visits = amira.get(f"/api/v1/tenancies/{tenancy}").json()["visits"]
        assert [one["after"] for one in visits] == ["week", "month1", "month3", "month6"]
        reminders = amira.get("/api/v1/reminders").json()["reminders"]
        assert [(one["kind"], one["tenancy"]) for one in reminders] == [("at_home", tenancy)] * 4
        for one in visits:
            assert plan(amira, rosa)["stage"] == "moved_in"
            body = {"result": "needs_help", "note": "The heating was broken"}
            assert send(amira, "POST", f"follow-ups/{one['id']}", body).status_code == 200
        assert plan(amira, rosa)["stage"] == "still_home"
        again = send(amira, "POST", f"follow-ups/{visits[0]['id']}", {"result": "home"})
        assert again.json()["code"] == "changed_meanwhile"

    def test_moving_out_ends_the_help_and_frees_the_home(self, amira, home, rosa):
        tenancy = moved_in(amira, home, rosa)
        [first, *_] = amira.get(f"/api/v1/tenancies/{tenancy}").json()["visits"]
        send(amira, "POST", f"follow-ups/{first['id']}", {"result": "moved_out"})
        shown = amira.get(f"/api/v1/tenancies/{tenancy}").json()
        assert shown["ended_on"] == str(clock.now().date())
        assert shown["help"] is None
        assert [one["result"] for one in shown["visits"]] == ["moved_out"]
        assert plan(amira, rosa)["stage"] == "plan_made"
        assert amira.get("/api/v1/reminders").json()["reminders"] == []
        assert len(amira.get("/api/v1/homes").json()["homes"]) == 1

    def test_rent_help_adds_up_after_a_change(self, monkeypatch):
        from modules.cases.homes import paid

        first = (date(2026, 10, 1), 18_000, date(2027, 3, 31))
        assert paid([first], date(2026, 10, 1), date(2026, 12, 25)) == (3, 54_000)
        assert paid([first], date(2026, 10, 1), date(2027, 9, 1)) == (6, 108_000)
        less = (date(2026, 12, 25), 10_000, date(2027, 6, 30))
        assert paid([first, less], date(2026, 10, 1), date(2027, 1, 1)) == (4, 64_000)
        none = (date(2026, 11, 15), 0, date(2026, 11, 15))
        assert paid([first, none], date(2026, 10, 1), date(2027, 1, 1)) == (2, 36_000)

    def test_a_month_that_is_shorter(self):
        from modules.cases.homes import later

        assert later(date(2026, 8, 31), 6) == date(2027, 2, 28)
        assert later(date(2026, 1, 31), 1) == date(2026, 2, 28)

    def test_a_case_with_rent_help_is_not_deleted_yet(self, world, amira, home, rosa):
        from modules.cases.api import closed_before

        moved_in(amira, home, rosa)
        far = clock.now() + timedelta(days=1)
        with rls.system():
            Case.objects.filter(pk=rosa).update(closed_at=clock.now())
            assert closed_before(world.ours.pk, far) == {}
            RentHelp.objects.update(until=clock.now().date() - timedelta(days=1))
            assert len(closed_before(world.ours.pk, far)) == 1
