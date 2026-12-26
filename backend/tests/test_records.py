"""How long records are kept, the copy for a guest, and deleting on request."""

import json
from datetime import timedelta

import pytest
from django.db import connection
from django.db.backends.postgresql.psycopg_any import DateTimeTZRange

from modules.access.models import Role
from modules.beds.models import Allocation, NightCount, WaitlistEntry
from modules.cases.models import Case, Note, NoteVersion
from modules.core import clock, rls
from modules.guests.models import Consent, Guest, GuestAlias, Household
from modules.records import keeping
from testing import send, signed_in


def days_ago(days):
    return clock.now() - timedelta(days=days)


@pytest.fixture
def past(world):
    """A guest who was here some days ago, for one night."""

    def make(nickname, left, *, site=None, bed=None, written=None):
        site = site or world.here
        guest = world.guest(nickname, site=site, waiting=False)
        bed = bed or world.bed(f"{nickname[:3]}-{left}", site=site)
        with rls.system():
            Guest.objects.filter(pk=guest.pk).update(created_at=days_ago(written or left + 1))
            Allocation.objects.create(
                bed=bed,
                guest=guest,
                kind="stay",
                period=DateTimeTZRange(days_ago(left) - timedelta(hours=12), days_ago(left)),
            )
        return guest

    return make


def case_of(world, guest, *, closed=None, started=400, note=None):
    author = world.staff(Role.CASE_WORKER)
    with rls.system():
        case = Case.objects.create(
            organisation=world.ours,
            site=world.here,
            guest=guest,
            started_at=days_ago(started),
            closed_at=closed and days_ago(closed),
        )
        if note is not None:
            made = Note.objects.create(case=case, author=author, written_at=days_ago(note))
            NoteVersion.objects.create(
                case=case, note=made, number=1, text="Invented secret", saved_at=days_ago(note)
            )
    return case


def names():
    with rls.system():
        return set(Guest.objects.values_list("nickname", flat=True))


def clean(world):
    from modules.access.api import organisations

    with rls.system():
        sites = organisations()[str(world.ours.pk)]
    keeping.clean_up(str(world.ours.pk), sites)


class TestCleanUp:
    def test_deletes_only_what_is_old_enough(self, world, past):
        past("Old", 800)
        past("Recent", 700)
        never, new = world.guest("Never", waiting=False), world.guest("New", waiting=False)
        with rls.system():
            Guest.objects.filter(pk=never.pk).update(created_at=days_ago(100))
            Guest.objects.filter(pk=new.pk).update(created_at=days_ago(80))
        clean(world)
        assert names() == {"Recent", "New"}
        clean(world)
        assert names() == {"Recent", "New"}

    def test_never_deletes_someone_who_is_here(self, world, past):
        long_here = world.stay("Long here", world.bed("1-01"))
        back = past("Back again", 800)
        at_door = world.guest("At the door", waiting=False)
        with rls.system():
            Guest.objects.update(created_at=days_ago(900))
            Allocation.objects.filter(guest=long_here).update(
                period=DateTimeTZRange(days_ago(900), None)
            )
            for guest in (back, at_door):
                WaitlistEntry.objects.create(
                    site=world.here, guest=guest, fits=["men"], since=days_ago(0)
                )
        clean(world)
        assert names() == {"Long here", "Back again", "At the door"}

    def test_never_deletes_someone_whom_a_case_worker_still_helps(self, world, past):
        moved_out = past("Moved out", 800)
        case_of(world, moved_out, note=20)
        clean(world)
        assert names() == {"Moved out"}

    def test_a_closed_case_goes_first_and_the_guest_stays(self, world, past):
        guest = past("Settled", 390)
        case_of(world, guest, closed=370, note=380)
        case_of(world, past("Open", 390), note=380)
        clean(world)
        assert names() == {"Settled", "Open"}
        with rls.system():
            assert Case.objects.count() == 1
            assert NoteVersion.objects.count() == 1

    def test_a_case_closes_when_someone_is_still_home_and_opens_again(self, world):
        from modules.cases.models import Stage

        worker = world.staff(Role.CASE_WORKER)
        client, guest = signed_in(worker), world.stay("Invented", world.bed())
        case = send(client, "POST", "cases", {"guest": guest.pk, "goals": []}).json()["id"]
        for version, (stage, closed) in enumerate(
            [(Stage.STILL_HOME, True), (Stage.MOVED_IN, False)], start=1
        ):
            body = {"version": version, "stage": stage, "goals": []}
            assert send(client, "PUT", f"cases/{case}", body).status_code < 300
            with rls.system():
                assert bool(Case.objects.get(pk=case).closed_at) is closed

    def test_the_organisation_chooses_the_months(self, world, past):
        past("Recent", 200)
        admin = signed_in(world.staff(Role.ORGANISATION_ADMIN))
        assert admin.get("/api/v1/keeping").json()["next_guests"] == 0
        body = {"guests": 6, "cases": 6, "never_stayed": 1}
        saved = send(admin, "PUT", "keeping", body).json()
        assert (saved["guests"], saved["next_guests"]) == (6, 1)
        assert send(admin, "PUT", "keeping", {**body, "guests": 0}).status_code == 400
        clean(world)
        assert names() == set()

    def test_runs_only_at_three_in_the_night(self, world, past, monkeypatch):
        past("Old", 800)
        night = clock.now().replace(hour=2, minute=0)
        monkeypatch.setattr(clock, "now", lambda: night)
        keeping.clean_up_where_it_is_time()
        assert names() == {"Old"}
        monkeypatch.setattr(clock, "now", lambda: night + timedelta(hours=1))
        keeping.clean_up_where_it_is_time()
        assert names() == set()

    @pytest.mark.parametrize(
        ("months", "expected"), [(1, "2027-02-28"), (13, "2026-02-28"), (3, "2026-12-31")]
    )
    def test_months_have_different_lengths(self, months, expected):
        end_of_march = clock.now().replace(year=2027, month=3, day=31)
        assert str(keeping.months_before(end_of_march, months).date()) == expected


@pytest.fixture
def manager(world):
    return signed_in(world.staff(Role.SHELTER_MANAGER))


def find(client, text="Uncommon", site="here"):
    return send(client, "POST", f"sites/{site}/guest-data", {"text": text})


class TestCopy:
    def test_has_everything_but_not_the_notes(self, world, past, manager):
        guest = past("Uncommon", 5)
        case_of(world, guest, note=3)
        with rls.system():
            GuestAlias.objects.create(guest=guest, nickname="Earlier")
            Consent.objects.create(
                guest=guest,
                purpose="health_details",
                recipient="partner_clinic",
                agreed=False,
                answered_at=days_ago(5),
            )
        found = find(manager).json()["found"]
        assert [(row["id"], row["bed"]) for row in found] == [(str(guest.pk), None)]
        answer = send(manager, "POST", f"sites/here/guest-data/{guest.pk}/copy")
        copy = answer.json()
        assert copy["people"][0]["earlier_names"] == ["Earlier"]
        assert len(copy["people"][0]["consents"]) == len(copy["stays"]) == len(copy["plans"]) == 1
        assert "Invented secret" not in answer.content.decode()

    def test_does_not_say_that_someone_was_at_a_protected_shelter(self, world, past, manager):
        guest = past("Uncommon", 5)
        secret = world.bed("S-1", site=world.there)
        with rls.system():
            Allocation.objects.create(
                bed=secret,
                guest=guest,
                kind="stay",
                period=DateTimeTZRange(days_ago(4), days_ago(3)),
            )
        answer = send(manager, "POST", f"sites/here/guest-data/{guest.pk}/copy").content.decode()
        assert "S-1" not in answer
        assert "There" not in answer

    def test_guests_of_other_shelters_are_not_found(self, world, past, manager):
        guest = past("Uncommon", 5, site=world.there)
        assert find(manager).json()["found"] == []
        assert find(manager, site="there").status_code == 404
        for action, body in (("copy", {}), ("delete", {"name": "Uncommon", "asked": True})):
            path = f"sites/here/guest-data/{guest.pk}/{action}"
            assert send(manager, "POST", path, body).status_code == 404


class TestDeleteOnRequest:
    def ask(self, client, guest, **changes):
        body = {"name": "Uncommon", "asked": True, **changes}
        return send(client, "POST", f"sites/here/guest-data/{guest.pk}/delete", body)

    def test_nothing_is_left_anywhere(self, world, past, manager):
        """Looks through every table of the database, also those of later steps."""
        guest = past("Uncommon", 5)
        case = case_of(world, guest, note=3)
        with rls.system():
            GuestAlias.objects.create(guest=guest, nickname="Uncommon too")
            WaitlistEntry.objects.create(site=world.here, guest=guest, fits=["men"])
        desk = signed_in(world.staff(Role.INTAKE_WORKER))
        twin = {"site": "here", "nickname": "Uncommon", "same_as": guest.pk}
        assert send(desk, "POST", "guests", twin).status_code == 201

        assert self.ask(manager, guest).status_code == 204

        with rls.system(), connection.cursor() as cursor:
            cursor.execute(
                "SELECT relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                "WHERE relkind = 'r' AND nspname = 'public'"
            )
            tables = [name for (name,) in cursor.fetchall()]
            for table in tables:
                if table == "access_auditevent":
                    continue  # Never deleted, and the system may not read it. It has no names.
                cursor.execute(f"SELECT to_jsonb(t) FROM {table} t")  # noqa: S608
                content = json.dumps(cursor.fetchall(), default=str)
                for trace in ("Uncommon", str(guest.pk), str(case.pk), "Invented secret"):
                    assert trace not in content, table

    @pytest.mark.parametrize("changes", [{"name": "Common"}, {"name": ""}, {"asked": False}])
    def test_needs_the_name_and_the_tick(self, past, manager, changes):
        guest = past("Uncommon", 5)
        assert self.ask(manager, guest, **changes).status_code == 400
        assert names() == {"Uncommon"}

    def test_refused_while_they_sleep_here(self, world, manager):
        guest = world.stay("Uncommon", world.bed())
        answer = self.ask(manager, guest)
        assert (answer.status_code, answer.json()["code"]) == (409, "sleeps_here")
        assert names() == {"Uncommon"}

    def test_refused_without_a_reason_while_they_sleep_elsewhere(self, world, past, manager):
        guest = past("Uncommon", 5)
        secret = world.bed("S-1", site=world.there)
        with rls.system():
            Allocation.objects.create(
                bed=secret, guest=guest, kind="stay", period=DateTimeTZRange(days_ago(1), None)
            )
        answer = self.ask(manager, guest)
        assert (answer.status_code, answer.json()["code"]) == (409, "not_now")
        assert "There" not in answer.content.decode()

    def test_the_family_stays_and_loses_the_name(self, world, manager):
        with rls.system():
            family = Household.objects.create(
                organisation=world.ours, name="Uncommon", adults=2, children=0
            )
        first, second = world.guest("Uncommon"), world.guest("Other")
        with rls.system():
            Guest.objects.filter(pk__in=[first.pk, second.pk]).update(household=family)
        assert self.ask(manager, first).status_code == 204
        with rls.system():
            family.refresh_from_db()
        assert (family.name, family.adults) == ("Other", 1)
        assert names() == {"Other"}

    def test_a_whole_family(self, world, manager):
        with rls.system():
            family = Household.objects.create(
                organisation=world.ours, name="Uncommon", adults=1, children=1
            )
            WaitlistEntry.objects.create(site=world.here, household=family, fits=["family"])
            Guest.objects.create(organisation=world.ours, nickname="Child", household=family)
        assert find(manager).json()["found"][0]["is_family"] is True
        assert self.ask(manager, family).status_code == 204
        assert names() == set()
        with rls.system():
            assert not Household.objects.exists()

    def test_the_numbers_of_past_nights_stay(self, world, past, manager):
        for number in range(6):
            past(f"Guest {number}", 2, bed=world.bed(f"1-{number}"))
        guest = past("Uncommon", 2)
        before = manager.get("/api/v1/reports").json()
        assert self.ask(manager, guest).status_code == 204
        assert manager.get("/api/v1/reports").json() == before
        with rls.system():
            assert NightCount.objects.count() == 90
