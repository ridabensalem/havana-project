"""Staff, roles, shelters and the audit trail."""

from datetime import timedelta
from uuid import uuid4

import pytest
from django.db import DatabaseError, connection, transaction
from django.test import Client

from modules.access.api import load_actor
from modules.access.models import AuditEvent, Organisation, Role, RoleAssignment, Site, StaffUser
from modules.access.tests.test_sign_in import AUTH, LOGIN, ME, PHONE, post, set_up_phone
from modules.beds.models import Allocation, Bed
from modules.core import clock, rls
from modules.core.models import AnsweredRequest
from testing import PASSWORD, send, signed_in

OWN_PASSWORD = f"{AUTH}/account/own-password"
CHOSEN = "copper-lantern-river-9"
NEW = {"name": "New", "email": "new@example.org", "role": "intake_worker", "site": "here"}


@pytest.fixture
def admin(world):
    return world.staff(Role.ORGANISATION_ADMIN)


@pytest.fixture
def boss(admin):
    return signed_in(admin)


def add(boss, *, key=None, **changes):
    return send(boss, "POST", "people", {**NEW, "until": None, **changes}, key=key)


def events(**filters):
    """The app user cannot read audit events as the system. An auditor can."""
    with transaction.atomic():
        auditor = StaffUser.objects.create_user(f"{uuid4()}@example.org", PASSWORD, name="Auditor")
        with rls.system():
            for organisation in Organisation.objects.all():
                RoleAssignment.objects.create(
                    staff=auditor,
                    role=Role.AUDITOR,
                    organisation=organisation,
                    starts_at=clock.now() - timedelta(days=1),
                )
        with rls.acting(load_actor(auditor).context()):
            return list(AuditEvent.objects.filter(**filters).order_by("id"))


class TestFirstPassword:
    def test_opens_only_the_page_to_choose_an_own_one(self, world, boss, client):
        first = add(boss).json()["first_password"]
        assert post(client, LOGIN, email="new@example.org", password=first).status_code == 200
        assert client.get(ME).json()["code"] == "new_password_needed"
        assert client.get(PHONE).json()["code"] == "new_password_needed"

        assert post(client, OWN_PASSWORD, password=first).json()["code"] == "same_password"
        assert post(client, OWN_PASSWORD, password="password").json()["code"] == "weak_password"
        assert post(client, OWN_PASSWORD, password="new").json()["code"] == "weak_password"
        assert post(client, OWN_PASSWORD, password=CHOSEN).status_code == 204

        assert client.get(ME).json()["code"] == "two_steps_needed"
        set_up_phone(client)
        assert client.get(ME).status_code == 200
        assert post(client, OWN_PASSWORD, password="another-long-one-7").status_code == 403

        again = Client(headers={"x-forwarded-for": "203.0.113.9"})
        assert post(again, LOGIN, email="new@example.org", password=first).status_code == 400

    def test_stops_after_seven_days(self, boss, client):
        first = add(boss).json()["first_password"]
        StaffUser.objects.filter(email="new@example.org").update(
            first_password_until=clock.real_now() - timedelta(minutes=1)
        )
        post(client, LOGIN, email="new@example.org", password=first)
        assert post(client, OWN_PASSWORD, password=CHOSEN).json()["code"] == "first_password_over"

    def test_is_stored_nowhere(self, boss):
        first = add(boss).json()["first_password"]
        with rls.system():
            assert not AnsweredRequest.objects.filter(body__icontains=first).exists()
        assert first not in StaffUser.objects.get(email="new@example.org").password

    def test_a_repeated_request_makes_one_account_and_a_password_that_works(self, boss, client):
        key = str(uuid4())
        lost, second = (add(boss, key=key).json()["first_password"] for _ in range(2))
        assert StaffUser.objects.filter(email="new@example.org").count() == 1
        assert post(client, LOGIN, email="new@example.org", password=lost).status_code == 400
        assert post(client, LOGIN, email="new@example.org", password=second).status_code == 200


class TestRoles:
    def test_the_last_day_counts_and_then_the_role_ends(self, world, boss, monkeypatch):
        today = clock.now().date()
        made = add(boss, until=today).json()
        person = StaffUser.objects.get(pk=made["id"])
        assert load_actor(person).has_role(Role.INTAKE_WORKER)
        later = clock.now() + timedelta(days=1)
        monkeypatch.setattr(clock, "now", lambda: later)
        assert load_actor(person).held == ()

    def test_give_and_end(self, world, boss):
        person = world.staff(Role.INTAKE_WORKER)
        theirs = signed_in(person)
        job = {"role": "case_worker", "site": "here", "until": None}
        assert theirs.get("/api/v1/cases").status_code == 403
        assert send(boss, "POST", f"people/{person.pk}/roles", job).status_code == 201
        assert theirs.get("/api/v1/cases").status_code == 200
        assert send(boss, "POST", f"people/{person.pk}/roles", job).json()["code"] == "has_role"
        shown = boss.get(f"/api/v1/people/{person.pk}").json()
        role = next(row["id"] for row in shown["roles"] if row["role"] == "case_worker")
        assert send(boss, "POST", f"roles/{role}/end").status_code == 204
        assert theirs.get("/api/v1/cases").status_code == 403
        assert sorted(event.action for event in events(about=person)) == [
            "role_ended:case_worker",
            "role_given:case_worker",
        ]

    @pytest.mark.parametrize(
        ("change", "code"),
        [
            ({"site": None}, "site_needed"),
            ({"site": "elsewhere"}, "site_needed"),
            ({"until": "2020-01-01"}, "day_passed"),
            ({"role": "volunteer"}, "invalid"),
        ],
    )
    def test_refused(self, boss, change, code):
        assert add(boss, **change).json()["code"] == code
        assert not StaffUser.objects.filter(email="new@example.org").exists()

    def test_an_admin_cannot_lock_themselves_out(self, admin, boss):
        role = boss.get(f"/api/v1/people/{admin.pk}").json()["roles"][0]["id"]
        for path in (f"roles/{role}/end", f"people/{admin.pk}/end"):
            assert send(boss, "POST", path).json()["code"] == "yourself"
        assert boss.get("/api/v1/people").status_code == 200

    def test_another_organisation_is_out_of_reach(self, world, boss):
        stranger = world.staff(Role.INTAKE_WORKER, organisation=world.theirs, site=world.elsewhere)
        with rls.system():
            role = RoleAssignment.objects.get(staff=stranger).pk
        job = {"role": "case_worker", "site": "here", "until": None}
        assert boss.get(f"/api/v1/people/{stranger.pk}").status_code == 404
        for path in (
            f"people/{stranger.pk}/end",
            f"people/{stranger.pk}/roles",
            f"roles/{role}/end",
        ):
            assert send(boss, "POST", path, job).status_code == 404
        assert str(stranger.pk) not in boss.get("/api/v1/people").content.decode()


class TestLostPhoneAndLeaving:
    def test_a_lost_phone_opens_nothing_any_more(self, world, boss, client):
        person = world.staff(Role.INTAKE_WORKER)
        post(client, LOGIN, email=person.email, password=PASSWORD)
        set_up_phone(client)
        assert client.get(ME).status_code == 200
        how = {"how": "I met them at the desk"}
        first = send(boss, "POST", f"people/{person.pk}/remove-phone", how).json()["first_password"]
        assert client.get(ME).status_code == 401, "the old session ends at once"
        assert post(client, LOGIN, email=person.email, password=PASSWORD).status_code == 400
        assert post(client, LOGIN, email=person.email, password=first).status_code == 200
        assert client.get(ME).json()["code"] == "new_password_needed"

    def test_the_manager_of_that_shelter_is_told(self, world, boss):
        person = world.staff(Role.INTAKE_WORKER)
        here, there = (
            signed_in(world.staff(Role.SHELTER_MANAGER, site=site))
            for site in (world.here, world.there)
        )
        send(boss, "POST", f"people/{person.pk}/remove-phone", {"how": "By phone"})
        notices = here.get("/api/v1/phone-notices").json()["notices"]
        assert [(row["name"], row["how"]) for row in notices] == [("Invented Person", "By phone")]
        assert there.get("/api/v1/phone-notices").json()["notices"] == []
        path = f"phone-notices/{notices[0]['id']}/seen"
        assert send(there, "POST", path).status_code == 404
        assert send(here, "POST", path).status_code == 204
        assert here.get("/api/v1/phone-notices").json()["notices"] == []

    def test_how_do_you_know_must_be_answered(self, world, boss):
        person = world.staff(Role.INTAKE_WORKER)
        answer = send(boss, "POST", f"people/{person.pk}/remove-phone", {"how": " "})
        assert answer.status_code == 400

    def test_an_ended_account_is_signed_out_and_stays_out(self, world, boss, client):
        person = world.staff(Role.INTAKE_WORKER)
        post(client, LOGIN, email=person.email, password=PASSWORD)
        set_up_phone(client)
        assert send(boss, "POST", f"people/{person.pk}/end").status_code == 204
        assert client.get(ME).status_code == 401
        assert post(client, LOGIN, email=person.email, password=PASSWORD).status_code == 400
        row = next(
            row
            for row in boss.get("/api/v1/people").json()["people"]
            if row["id"] == str(person.pk)
        )
        assert row["ended_at"]
        assert row["roles"] == []
        assert row["name"] == "Invented Person", "what they wrote keeps their name"


class TestShelters:
    def test_add_a_shelter_with_a_room_and_beds(self, world, boss):
        body = {"name": "Maple House", "protected": True, "timezone": None, "minutes_by_van": 9}
        slug = send(boss, "POST", "shelters", body).json()["slug"]
        assert slug == "maple-house"
        room = {"name": "Room 2", "kind": "women", "beds": 2}
        made = send(boss, "POST", f"shelters/{slug}/rooms", room).json()["id"]
        shown = boss.get(f"/api/v1/shelters/{slug}").json()["rooms"][0]
        assert [bed["label"] for bed in shown["beds"]] == ["2-01", "2-02"]
        assert shown["next_label"] == "2-03"
        assert send(boss, "POST", f"rooms/{made}/beds", {"label": "2-03"}).status_code == 201
        assert send(boss, "POST", f"rooms/{made}/beds", {"label": "2-03"}).status_code == 409
        with rls.system():
            assert Site.objects.get(slug=slug).protected

    def test_there_is_no_place_for_an_address(self, world, boss):
        assert not [field.name for field in Site._meta.get_fields() if "address" in field.name]
        body = {"name": "Maple", "protected": True, "timezone": None, "minutes_by_van": None}
        answer = send(boss, "POST", "shelters", {**body, "address": "Invented Lane 1"})
        assert "Invented Lane" not in answer.content.decode()
        assert "Invented Lane" not in boss.get("/api/v1/shelters").content.decode()

    def test_a_closed_bed_cannot_be_given_until_it_opens(self, world, boss):
        bed, guest = world.bed(), world.guest()
        desk = signed_in(world.staff(Role.INTAKE_WORKER))
        wish = {"bed": bed.pk, "guest": guest.pk}
        assert send(boss, "POST", f"beds/{bed.pk}/close", {"reason": "pests"}).status_code == 204
        assert send(desk, "POST", "bed-holds", wish).status_code == 409
        assert send(desk, "POST", f"beds/{bed.pk}/ready").status_code == 409
        assert send(boss, "POST", f"beds/{bed.pk}/open").status_code == 204
        assert send(desk, "POST", "bed-holds", wish).status_code == 201

    def test_a_bed_with_a_guest_cannot_be_closed(self, world, boss):
        bed = world.bed()
        world.stay("Invented", bed)
        answer = send(boss, "POST", f"beds/{bed.pk}/close", {"reason": "repair"})
        assert (answer.status_code, answer.json()["code"]) == (409, "bed_taken")

    def test_a_held_bed_cannot_be_closed(self, world, boss):
        bed, guest = world.bed(), world.guest()
        desk = signed_in(world.staff(Role.INTAKE_WORKER))
        send(desk, "POST", "bed-holds", {"bed": bed.pk, "guest": guest.pk})
        assert send(boss, "POST", f"beds/{bed.pk}/close", {"reason": "repair"}).status_code == 409

    def test_beds_of_another_organisation_do_not_exist(self, world, boss):
        bed = world.bed(site=world.elsewhere)
        with rls.system():
            room = bed.room_id
        assert send(boss, "POST", f"beds/{bed.pk}/close", {"reason": "repair"}).status_code == 404
        assert send(boss, "POST", f"rooms/{room}/beds", {"label": "9"}).status_code == 404
        assert boss.get("/api/v1/shelters/elsewhere").status_code == 404

    def test_an_admin_reads_beds_but_no_guests_even_in_the_database(self, world, admin):
        world.stay("Invented", world.bed())
        with rls.acting(load_actor(admin).context()):
            assert Bed.objects.count() == 1
            assert Allocation.objects.count() == 0
            with connection.cursor() as cursor:
                for table in ("guests_guest", "beds_waitlistentry", "beds_nightcount"):
                    cursor.execute(f"SELECT count(*) FROM {table}")  # noqa: S608
                    assert cursor.fetchone() == (0,)


class TestAuditTrail:
    def read(self, world, query=""):
        client = signed_in(world.staff(Role.AUDITOR))
        return client.get(f"/api/v1/audit-events{query}")

    def test_a_guest_is_a_code_and_never_a_name_or_an_id(self, world):
        bed, guest = world.bed(), world.guest("Uncommon")
        desk = signed_in(world.staff(Role.INTAKE_WORKER))
        held = send(desk, "POST", "bed-holds", {"bed": bed.pk, "guest": guest.pk}).json()["id"]
        send(desk, "DELETE", f"bed-holds/{held}")
        answer = self.read(world)
        rows = [row for row in answer.json()["results"] if row["guest"]]
        assert {row["action"] for row in rows} == {"hold_released", "bed_held"}
        assert rows[0]["guest"] == rows[1]["guest"]
        assert rows[0]["guest"].startswith("G-")
        assert "Uncommon" not in answer.content.decode()
        assert str(guest.pk) not in answer.content.decode()

    def test_filters(self, world, boss):
        person = world.staff(Role.INTAKE_WORKER)
        job = {"role": "case_worker", "site": "there", "until": None}
        send(boss, "POST", f"people/{person.pk}/roles", job)
        found = self.read(world, "?action=role_given&site=there").json()["results"]
        assert [(row["action"], row["about"]) for row in found] == [
            ("role_given:case_worker", "Invented Person")
        ]
        today = clock.now().date()
        assert self.read(world, f"?since={today}&until={today}").json()["results"]
        yesterday = today - timedelta(days=1)
        assert self.read(world, f"?until={yesterday}").json()["results"] == []
        assert self.read(world, "?since=nonsense").status_code == 400
        filters = signed_in(world.staff(Role.AUDITOR)).get("/api/v1/audit-filters").json()
        assert "role_given" in filters["actions"]
        assert {site["slug"] for site in filters["sites"]} == {"here", "there"}

    def test_an_auditor_changes_nothing_in_any_table(self, world):
        """Not one row, whatever the code of a view would allow."""
        world.stay("Invented", world.bed())
        auditor = world.staff(Role.AUDITOR)
        send(
            signed_in(world.staff(Role.ORGANISATION_ADMIN)),
            "PUT",
            "keeping",
            {"guests": 20, "cases": 10, "never_stayed": 2},
        )
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT c.relname, a.attname FROM pg_class c JOIN pg_attribute a "
                "ON a.attrelid = c.oid AND a.attnum = 1 "
                "WHERE c.relrowsecurity AND c.relkind = 'r' ORDER BY 1"
            )
            tables = cursor.fetchall()
        assert len(tables) > 25
        for table, column in tables:
            changes = (
                f"DELETE FROM {table}",  # noqa: S608
                f"UPDATE {table} SET {column} = {column}",  # noqa: S608
            )
            for change in changes:
                with rls.acting(load_actor(auditor).context()), connection.cursor() as cursor:
                    try:
                        with transaction.atomic():
                            cursor.execute(change)
                    except DatabaseError as error:
                        assert "permission denied" in str(error), change
                        continue
                    assert cursor.rowcount == 0, change


class TestLastChanges:
    def test_shows_who_changed_an_account(self, boss, admin):
        person = add(boss).json()["id"]
        role = {"role": "auditor", "site": None, "until": None}
        send(boss, "POST", f"people/{person}/roles", role)
        rows = boss.get(f"/api/v1/people/{person}").json()["changes"]
        assert {row["action"] for row in rows} == {
            "account_made",
            "role_given:intake_worker",
            "role_given:auditor",
        }
        assert {row["by"] for row in rows} == {admin.name}

    def test_an_admin_reads_nothing_else_in_the_audit_trail(self, world, boss, admin):
        """The database allows account changes of their own organisation, and no more."""
        add(boss)
        world.stay("Invented", world.bed())
        with rls.acting(load_actor(admin).context()):
            seen = list(AuditEvent.objects.values_list("action", "about_id", "guest_id"))
        assert {action for action, _, _ in seen} == {"account_made", "role_given:intake_worker"}
        assert all(about and not guest for _, about, guest in seen)
        elsewhere = world.staff(Role.ORGANISATION_ADMIN, organisation=world.theirs)
        with rls.acting(load_actor(elsewhere).context()):
            assert not AuditEvent.objects.exists()
