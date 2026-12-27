"""What a manager can do on a cold night, and what the numbers may never hide."""

import json
from datetime import timedelta
from uuid import uuid4

import pytest
from django.core import mail
from django.core.management import call_command
from django.test import Client

from modules.access.api import Role
from modules.beds.models import Bed, WaitlistEntry
from modules.core import clock, messages, rls
from modules.outreach.models import Alert, Contact, NightResult, Trip
from modules.volunteers.models import HeldSkill, Shift, Signup, Volunteer
from testing import LONG_AGO, send, signed_in
from tests.cold import Outside, look, put_in_team, readings

REASON = {"reason": "The forecast was wrong."}


@pytest.fixture
def night(world, moving):
    """The plan is open. One open shelter with one bed, and a team outside."""

    class Night:
        clock = moving
        manager = signed_in(world.staff(Role.SHELTER_MANAGER))
        desk = signed_in(world.staff(Role.INTAKE_WORKER))
        worker = world.staff(Role.OUTREACH_WORKER)
        north = put_in_team(worker, world.ours, "Team North")
        south = put_in_team(world.staff(Role.OUTREACH_WORKER), world.ours, "Team South")
        phone = Outside(worker)
        bed = world.bed("1-01")

        def sees(self):
            answer = self.manager.get("/api/v1/cold-plans/tonight")
            assert answer.status_code == 200, answer.content
            return answer.json()

        def promise(self):
            found = self.sees()["promise"]
            return tuple(
                found[key] for key in ("asked", "have_bed", "on_the_way", "turned_away", "waiting")
            )

        def close(self, status=204):
            path = f"cold-plans/{self.sees()['plan']['id']}/override"
            assert send(self.manager, "POST", path, REASON).status_code == status

        def refuse(self):
            for ask in self.desk.get("/api/v1/outreach/requests").json()["requests"]:
                send(self.desk, "POST", f"outreach/requests/{ask['id']}/no-bed")

        def ride(self, *people, team=None, to="here", arrives="19:10"):
            body = {"people": people, "to": to, "arrives": arrives}
            return send(self.manager, "POST", f"cold-plans/rides/{(team or self.north).pk}", body)

        def guest(self, contact):
            with rls.system():
                return Contact.objects.get(pk=contact).guest_id

        def hold(self, contact, bed=None):
            body = {"bed": (bed or self.bed).pk, "guest": self.guest(contact)}
            answer = send(self.desk, "POST", "bed-holds", body)
            assert answer.status_code in (200, 201), answer.content
            return answer.json()["id"]

    moving.forecast = readings(*[-6] * 17, *[3] * 10)
    look(world)
    moving.at(18)
    return Night()


class TestTurnedAway:
    def test_who_still_waits_is_not_turned_away_and_not_hidden(self, night):
        night.phone.meets("One")
        assert night.promise() == (1, 0, 0, 0, 1)

    def test_when_every_shelter_refused(self, night):
        night.phone.meets("One", "Old harbour")
        night.refuse()
        assert night.promise() == (1, 0, 0, 1, 0)
        (gone,) = night.sees()["promise"]["gone"]
        assert (gone["name"], gone["place"], gone["team"]) == ("One", "Old harbour", "Team North")
        assert gone["refused_at"] == "2026-12-25T18:00:00Z"

    def test_not_when_they_get_a_bed_after_all(self, night):
        contact = night.phone.meets("One")
        night.refuse()
        night.hold(contact)
        assert night.promise() == (1, 1, 0, 0, 0)

    def test_everyone_without_a_bed_when_the_plan_closes(self, night):
        night.phone.meets("One")
        night.close()
        assert night.promise() == (1, 0, 0, 1, 0)
        assert night.sees()["promise"]["gone"][0]["refused_at"] is None

    def test_a_ride_that_never_came_does_not_count_for_long(self, night):
        contact = night.phone.meets("One")
        assert night.ride(contact).status_code == 204
        assert night.promise() == (1, 0, 1, 0, 0)
        night.clock.at(20, 11)
        assert night.promise() == (1, 0, 0, 0, 1)

    def test_who_no_longer_wants_a_bed_did_not_ask(self, night):
        night.phone.meets("One", wants_bed=False)
        assert night.promise() == (0, 0, 0, 0, 0)

    def test_the_morning_adds_everyone_at_the_door(self, night, world):
        family = 3
        with rls.system():
            from modules.guests.models import Household

            home = Household.objects.create(
                organisation=world.ours, name="Invented family", adults=2, children=1
            )
            WaitlistEntry.objects.create(
                site=world.here, household=home, fits=["family"], since=night.clock.now
            )
        world.guest("At the door")
        contact = night.phone.meets("One")
        hold = night.hold(contact)
        send(night.desk, "POST", "stays", {"hold": hold})
        assert night.promise() == (1, 1, 0, 0, 0)
        night.clock.at(9, 1)
        look(world)
        assert night.promise() == (2 + family, 1, 0, 1 + family, 0)

    def test_the_morning_count_never_changes_again(self, night, world):
        night.phone.meets("One")
        night.clock.at(9, 1)
        look(world)
        before = night.promise()
        assert before == (1, 0, 0, 1, 0)
        with rls.system():
            Contact.objects.all().delete()
        look(world)
        assert night.promise() == before
        with rls.system():
            assert NightResult.objects.count() == 1

    def test_a_guest_who_left_early_had_a_bed(self, night, world):
        contact = night.phone.meets("One")
        stay = send(night.desk, "POST", "stays", {"hold": night.hold(contact)}).json()["id"]
        night.clock.at(8)
        send(night.desk, "POST", f"stays/{stay}/check-out", {"destination": "not_said"})
        night.clock.at(9, 1)
        look(world)
        assert night.promise() == (1, 1, 0, 0, 0)

    def test_a_mild_night_is_not_counted(self, world, moving):
        moving.forecast = readings(*[3] * 30)
        moving.at(9, 1)
        look(world)
        with rls.system():
            assert not NightResult.objects.exists()


class TestByHand:
    def test_closing_needs_a_reason(self, night):
        path = f"cold-plans/{night.sees()['plan']['id']}/override"
        for body in ({}, {"reason": "  "}):
            assert send(night.manager, "POST", path, body).status_code == 400
        assert night.sees()["plan"]["is_open"]

    def test_closing_tells_everyone_once_and_the_forecast_cannot_reopen_it(
        self, night, world, django_capture_on_commit_callbacks
    ):
        with django_capture_on_commit_callbacks(execute=True):
            night.close()
        with rls.system():
            told = Alert.objects.filter(kind="closed")
            assert told.count() == 4
            assert told.filter(channel="sms").count() == 2
        assert [kind for _, kind in messages.service().sent] == ["cold_plan_closed"] * 4
        for hour in (19, 23, 4, 11):
            night.clock.at(hour)
            look(world)
        plan = night.sees()["plan"]
        assert (plan["is_open"], plan["close_reason"]) == (False, REASON["reason"])
        assert plan["closed_by"] == "Invented Person"

    def test_the_next_cold_night_opens_by_itself(self, night, world):
        night.close()
        night.clock.now += timedelta(days=1)
        night.clock.forecast = readings(*[-6] * 40, start=night.clock.now)
        look(world)
        assert night.sees()["plan"]["is_open"]

    def test_a_person_can_open_it_again_and_it_stays(self, night, world):
        night.close()
        assert send(night.manager, "POST", "cold-plans", REASON).status_code == 204
        night.clock.forecast = readings(*[9] * 40)
        for hour in (1, 6, 11):
            night.clock.at(hour)
            look(world)
            assert night.sees()["plan"]["is_open"]
        night.clock.now += timedelta(hours=2)
        look(world)
        assert night.sees()["plan"] is None or not night.sees()["plan"]["is_open"]

    def test_two_managers_at_once(self, night):
        path = f"cold-plans/{night.sees()['plan']['id']}/override"
        assert send(night.manager, "POST", path, REASON).status_code == 204
        assert send(night.manager, "POST", path, REASON).status_code == 409
        assert send(night.manager, "POST", "cold-plans", REASON).status_code == 204
        assert send(night.manager, "POST", "cold-plans", REASON).status_code == 409
        # An old screen may not close the new plan.
        assert send(night.manager, "POST", path, REASON).status_code == 409

    def test_it_opens_without_any_forecast(self, night, world):
        night.close()
        with rls.system():
            from modules.outreach.models import Forecast

            Forecast.objects.all().delete()
        night.clock.forecast = ()
        assert send(night.manager, "POST", "cold-plans", REASON).status_code == 204
        current = night.desk.get("/api/v1/cold-plans/current").json()["plan"]
        assert current["lowest_temperature"] is None

    def test_both_are_in_the_audit_trail(self, night, world):
        night.close()
        auditor = signed_in(world.staff(Role.AUDITOR))
        found = auditor.get("/api/v1/audit-events?action=cold_plan_closed").json()
        assert REASON["reason"] in json.dumps(found)


class TestRides:
    def test_a_ride_shows_the_team_and_the_shelter(self, night):
        contact = night.phone.meets("One")
        assert night.ride(contact).status_code == 204
        team = night.sees()["teams"][0]
        assert team["ride"] == {
            "first": "One", "more": 0, "site": "Here", "arrives_at": "2026-12-25T19:10:00Z",
        }  # fmt: skip
        (row,) = night.phone.client.get("/api/v1/outreach/tonight").json()["contacts"]
        assert row["ride"]["team"] == "Team North"
        board = night.desk.get("/api/v1/sites/here/board").json()
        assert [entry["coming_by_van"] for entry in board["waiting"]] == [True]

    def test_not_to_a_shelter_without_enough_beds(self, night):
        two = [night.phone.meets(name) for name in ("One", "Two")]
        answer = night.ride(*two)
        assert answer.status_code == 409
        assert answer.json()["code"] == "not_enough_beds"
        # With a bed held there, one of them needs no other one.
        night.hold(two[0])
        assert night.ride(two[0]).status_code == 204

    def test_never_to_a_protected_shelter(self, night, world):
        world.bed("9-01", site=world.there, kind="women")
        contact = night.phone.meets("One")
        found = night.manager.get(f"/api/v1/cold-plans/rides/{night.north.pk}").json()
        assert [site["name"] for site in found["shelters"]] == ["Here"]
        assert night.ride(contact, to="there").status_code == 404

    def test_a_bed_held_at_a_protected_shelter_is_not_named(self, night, world):
        contact = night.phone.meets("One")
        bed = world.bed("9-01", site=world.there, kind="women")
        with rls.system():
            WaitlistEntry.objects.create(
                site=world.there, guest_id=night.guest(contact), fits=[], since=clock.now()
            )
        there = signed_in(world.staff(Role.INTAKE_WORKER, site=world.there))
        body = {"bed": bed.pk, "guest": night.guest(contact)}
        assert send(there, "POST", "bed-holds", body).status_code in (200, 201)
        answer = night.manager.get(f"/api/v1/cold-plans/rides/{night.north.pk}")
        (row,) = answer.json()["people"]
        assert (row["bed_held"], row["held_at"]) == (True, None)
        assert "There" not in answer.content.decode()

    def test_another_team_can_take_over(self, night):
        contact = night.phone.meets("One")
        night.ride(contact)
        assert night.ride(contact, team=night.south, arrives="19:40").status_code == 204
        north, south = night.sees()["teams"]
        assert north["ride"] is None
        assert south["ride"]["first"] == "One"

    def test_a_new_plan_replaces_the_old_one(self, night, world):
        world.bed("1-02")
        one, two = night.phone.meets("One"), night.phone.meets("Two")
        night.ride(one)
        night.ride(two)
        assert night.sees()["teams"][0]["ride"]["first"] == "Two"
        assert night.promise() == (2, 0, 1, 0, 1)

    def test_not_for_someone_who_sleeps_or_did_not_ask(self, night):
        contact = night.phone.meets("One")
        send(night.desk, "POST", "stays", {"hold": night.hold(contact)})
        assert night.ride(contact).status_code == 409
        assert night.ride(uuid4()).status_code == 409

    def test_another_organisation_finds_nothing(self, night, world):
        contact = night.phone.meets("One")
        stranger = signed_in(
            world.staff(Role.SHELTER_MANAGER, organisation=world.theirs, site=world.elsewhere)
        )
        path = f"cold-plans/rides/{night.north.pk}"
        body = {"people": [contact], "to": "here", "arrives": "19:10"}
        assert stranger.get(f"/api/v1/{path}").status_code == 404
        assert send(stranger, "POST", path, body).status_code == 404
        with rls.system():
            assert not Trip.objects.exists()

    def test_a_moment_that_has_passed(self, night):
        contact = night.phone.meets("One")
        assert night.ride(contact, arrives="17:00").status_code == 409
        assert night.ride(contact, arrives="01:00").status_code == 204


class TestExtraBeds:
    path = "cold-plans/extra-beds/here"

    @pytest.fixture(autouse=True)
    def space(self, night, world):
        self.night, self.world = night, world
        call_command("extra_space", "here", "Hall", "4")

    def ready(self, number):
        return send(self.night.manager, "PUT", self.path, {"ready": number})

    def show(self):
        return send(self.night.manager, "POST", f"{self.path}/show")

    def hall(self):
        rooms = self.night.desk.get("/api/v1/sites/here/board").json()["rooms"]
        return next((room for room in rooms if room["kind"] == "extra"), None)

    def bed_in_hall(self, place=0):
        with rls.system():
            return Bed.objects.get(pk=self.hall()["beds"][place]["id"])

    def test_only_a_person_puts_them_on_the_board(self):
        assert self.show().status_code == 409
        assert self.ready(3).json()["ready"] == 3
        assert self.hall() is None
        assert self.show().json()["on_board"]
        assert [bed["status"] for bed in self.hall()["beds"]] == ["free"] * 3

    def test_not_more_than_there_is_space(self):
        assert self.ready(5).status_code == 409
        assert self.ready(0).status_code == 400

    def test_the_number_can_change_but_nobody_loses_a_bed(self):
        self.ready(3), self.show()
        for name, place in (("One", 0), ("Two", 2)):
            self.night.hold(self.night.phone.meets(name), self.bed_in_hall(place))
        assert self.ready(1).json()["code"] == "beds_taken"
        assert self.ready(2).status_code == 200
        assert [bed["status"] for bed in self.hall()["beds"]] == ["held", "held"]
        self.ready(4)
        assert len(self.hall()["beds"]) == 4

    def test_when_the_plan_closes_who_has_one_keeps_it(self):
        self.ready(2), self.show()
        first = self.bed_in_hall()
        hold = self.night.hold(self.night.phone.meets("One"), first)
        other = self.bed_in_hall(1)
        self.night.close()
        assert [bed["status"] for bed in self.hall()["beds"]] == ["held"]
        assert send(self.night.desk, "POST", "stays", {"hold": hold}).status_code in (200, 201)
        guest = self.world.guest()
        body = {"bed": other.pk, "guest": guest.pk}
        assert send(self.night.desk, "POST", "bed-holds", body).status_code == 409

    def test_no_plan_no_extra_beds(self):
        self.night.close()
        assert self.ready(2).json()["code"] == "no_plan"

    def test_the_page_reminds_when_no_regular_bed_suits(self):
        def reminds():
            return self.night.sees()["shelters"][0]["show_extra_beds"]

        self.ready(2)
        self.world.guest("One", fits=("women",))
        assert reminds()
        self.show()
        assert not reminds()

    def test_no_reminder_while_a_regular_bed_suits(self):
        self.ready(2)
        self.world.guest("One", fits=("men",))
        assert not self.night.sees()["shelters"][0]["show_extra_beds"]

    def test_the_admin_and_the_reports_see_only_regular_beds(self):
        self.ready(2), self.show()
        admin = signed_in(self.world.staff(Role.ORGANISATION_ADMIN))
        rooms = admin.get("/api/v1/shelters/here").json()["rooms"]
        assert [room["kind"] for room in rooms] == ["men"]

    def test_a_manager_of_another_shelter_cannot(self):
        other = signed_in(self.world.staff(Role.SHELTER_MANAGER, site=self.world.there))
        assert send(other, "PUT", self.path, {"ready": 1}).status_code == 404
        assert other.get("/api/v1/cold-plans/tonight").status_code == 200

    def test_closing_them_by_hand(self):
        self.ready(2), self.show()
        answer = send(self.night.manager, "DELETE", self.path).json()
        assert (answer["ready"], answer["on_board"]) == (0, False)
        assert self.hall() is None


def test_what_the_phone_wrote_stays_with_its_team(night, world):
    """Managers see who asked. The steps of the phone are not theirs, nor are other people."""
    from modules.access.api import load_actor
    from modules.outreach.models import SyncAction

    night.phone.meets("One")
    night.phone.meets("Two", wants_bed=False)
    user = world.staff(Role.SHELTER_MANAGER)
    with rls.acting(load_actor(user).context()):
        assert [row.name for row in Contact.objects.all()] == ["One"]
        assert not SyncAction.objects.exists()


def test_the_kitchen_hears_of_the_plan_but_of_nobody(night, world):
    cook = signed_in(world.staff(Role.KITCHEN_LEAD))
    night.phone.meets("Quite Invented")
    answer = cook.get("/api/v1/sites/here/kitchen")
    assert answer.json()["dinner"]["cold_night"] is True
    assert "Quite Invented" not in answer.content.decode()
    assert cook.get("/api/v1/cold-plans/tonight").status_code == 403


class TestNightTeam:
    """V2: someone cancels a night. Everyone who can and is free hears it."""

    @pytest.fixture(autouse=True)
    def mailbox(self, settings, night, world):
        settings.DEMO_MODE = False
        settings.EMAIL_HOST = "mail.example.org"
        settings.CELERY_TASK_ALWAYS_EAGER = True
        self.night, self.world = night, world
        self.by = world.staff(Role.SHELTER_MANAGER)
        self.shift = self.make_shift(20, 12, skill="driving")

    def make_shift(self, hour, hours, *, day=0, skill="", places=1):
        start = self.night.clock.now.replace(hour=hour, minute=0) + timedelta(days=day)
        with rls.system():
            return Shift.objects.create(
                site=self.world.here, code=uuid4().hex, name="Night team", places=places,
                starts_at=start, ends_at=start + timedelta(hours=hours), skill=skill,
                published_by=self.by,
            )  # fmt: skip

    def volunteer(self, name, *shifts, skill="driving"):
        """Someone who has helped before."""
        before = self.make_shift(9, 2, day=-9)
        with rls.system():
            person = Volunteer.objects.create(
                name=name, email=f"{name.split()[0].lower()}@example.org", created_at=LONG_AGO
            )
            for shift in (before, *shifts):
                period = (shift.starts_at, shift.ends_at)
                Signup.objects.create(shift=shift, volunteer=person, period=period)
            if skill:
                HeldSkill.objects.create(volunteer=person, skill=skill)
        return person

    def key(self, email, capture):
        with capture(execute=True):
            send(Client(), "POST", "public/my-shifts/new-link", {"email": email})
        return mail.outbox.pop().body.partition("#")[2].split()[0]

    def test_the_first_one_has_the_shift(self, django_capture_on_commit_callbacks):
        capture = django_capture_on_commit_callbacks
        self.volunteer("Ana Away", self.shift)
        self.volunteer("Ben Free")
        self.volunteer("Cleo Free")
        self.volunteer("Dan Unskilled", skill="")
        self.volunteer("Eve Busy", self.make_shift(19, 3))
        body = {"key": self.key("ana@example.org", capture), "shift": self.shift.code}
        with capture(execute=True):
            assert send(Client(), "POST", "public/my-shifts/give-back", body).status_code == 200
        assert {message.to[0] for message in mail.outbox} == {"ben@example.org", "cleo@example.org"}
        assert self.night.sees()["night_team"] == {"names": [], "needed": 1}
        assert "Night team" in mail.outbox[0].body
        assert "20:00" in mail.outbox[0].body
        self.night.clock.now += timedelta(minutes=90)  # Longer than another link lasts.
        news = [
            send(
                Client(), "POST", "public/my-shifts",
                {"key": message.body.partition("#")[2].split()[0]},
            ).json()["news"]["outcome"]
            for message in mail.outbox
        ]  # fmt: skip
        assert news == ["taken", "full"]
        assert len(self.night.sees()["night_team"]["names"]) == 1

    def test_a_shift_by_day_asks_nobody(self, django_capture_on_commit_callbacks):
        day = self.make_shift(19, 3)
        self.volunteer("Ana Away", day)
        self.volunteer("Ben Free")
        key = self.key("ana@example.org", django_capture_on_commit_callbacks)
        with django_capture_on_commit_callbacks(execute=True):
            send(Client(), "POST", "public/my-shifts/give-back", {"key": key, "shift": day.code})
        assert mail.outbox == []


def test_the_demo_evening_shows_the_numbers_of_the_design(db, client, settings):
    settings.DEMO_MODE, settings.DEMO_CLOCK = True, "frozen"
    client.post("/api/v1/demo/reset")
    client.post("/api/v1/demo/login", {"persona": "helena"}, content_type="application/json")
    found = client.get("/api/v1/cold-plans/tonight").json()
    promise = found["promise"]
    assert [promise[key] for key in ("asked", "have_bed", "on_the_way", "turned_away")] == [
        *(9, 7, 2, 0)
    ]
    assert promise["waiting"] == 0
    assert [(s["name"], s["free"], s["show_extra_beds"]) for s in found["shelters"]] == [
        ("Harbour Street", 6, False),
        ("Linden House", 4, False),
        ("Rowan House", 2, False),
    ]
    assert found["teams"][0]["ride"]["first"] == "Emre"
    assert found["teams"][0]["ride"]["more"] == 1
    assert [team["offline"] for team in found["teams"]] == [False, True]
    assert found["night_team"] == {"names": ["Ines P.", "Karim B."], "needed": 2}
    assert len(found["readings"]) == 16
