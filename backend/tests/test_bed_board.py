import json
from collections import Counter

import pytest
from django.core.management import call_command

from modules.access.api import Role, load_actor
from modules.access.models import AuditEvent
from modules.beds.models import Allocation, Bed, Room, WaitlistEntry
from modules.core import rls
from modules.guests.models import Guest, Household
from testing import send, signed_in

BOARD = "/api/v1/sites/harbour-street/board"


@pytest.fixture
def dana(db, client, settings):
    settings.DEMO_MODE, settings.DEMO_CLOCK = True, "frozen"
    call_command("seed_demo")
    client.post("/api/v1/demo/login", {"persona": "dana"}, content_type="application/json")
    return client


def beds(board):
    return {bed["label"]: bed for room in board["rooms"] for bed in room["beds"]}


def test_demo_board_has_the_30_beds_of_the_design(dana):
    board = dana.get(BOARD).json()
    counts = {"all": 30, "free": 6, "held": 2, "occupied": 20, "cleaning": 1, "closed": 1}
    assert board["counts"] == counts
    real = Counter(bed["status"] for bed in beds(board).values())
    assert {"all": real.total(), **real} == counts
    assert [(room["name"], room["kind"], len(room["beds"])) for room in board["rooms"]] == [
        ("Room 1", "men", 12),
        ("Room 2", "women", 8),
        ("Room 3", "family", 4),
        ("Room 4", "family", 4),
        ("Room 5", "step_free", 2),
    ]


def test_demo_board_shows_the_facts_of_the_design(dana):
    board = dana.get(BOARD).json()
    assert board["now"] == "2026-12-25T18:40:00Z"
    assert board["site"]["timezone"] == "UTC"
    shown = beds(board)
    assert shown["1-01"]["allocation"]["who"]["name"] == "Old Tom"
    assert shown["1-09"]["allocation"]["ends_at"] == "2026-12-25T18:49:00Z"
    assert shown["2-07"]["allocation"]["ends_at"] == "2026-12-25T18:53:00Z"
    assert shown["3-01"]["allocation"]["who"]["type"] == "household"
    assert shown["1-07"]["allocation"] is None
    assert shown["5-02"]["closed_reason"] == "repair"
    assert [entry["who"]["name"] for entry in board["waiting"]] == [
        "Sami",
        "Mina",
        "Emre",
        "Joel",
        "Tess",
        "The Haddad family",
    ]
    assert board["other_shelters"] == [
        {"name": "Linden House", "protected": False, "free": 4},
        {"name": "Rowan House", "protected": True, "free": 2},
    ]


def test_a_held_guest_leaves_the_waiting_list_until_the_hold_is_released(dana):
    board = dana.get(BOARD).json()
    sami = board["waiting"][0]["who"]
    body = {"bed": beds(board)["1-07"]["id"], "guest": sami["id"]}
    held = send(dana, "POST", "bed-holds", body).json()

    def names():
        return [entry["who"]["name"] for entry in dana.get(BOARD).json()["waiting"]]

    assert "Sami" not in names()
    send(dana, "DELETE", f"bed-holds/{held['id']}")
    assert "Sami" in names()


def test_a_household_can_be_held(dana):
    board = dana.get(BOARD).json()
    haddad = board["waiting"][-1]["who"]
    body = {"bed": beds(board)["4-01"]["id"], "household": haddad["id"]}
    assert send(dana, "POST", "bed-holds", body).status_code == 201
    shown = beds(dana.get(BOARD).json())["4-01"]
    assert (shown["status"], shown["allocation"]["who"]) == ("held", haddad)


def test_reset_brings_the_evening_back_with_the_same_ids(dana):
    before = dana.get(BOARD).json()
    body = {
        "bed": beds(before)["1-07"]["id"],
        "guest": before["waiting"][0]["who"]["id"],
    }
    send(dana, "POST", "bed-holds", body)
    assert dana.get(BOARD).json() != before
    assert dana.post("/api/v1/demo/reset").status_code == 204
    assert dana.get(BOARD).json() == before


def test_board_of_another_shelter_is_not_found(world):
    client = signed_in(world.staff(Role.INTAKE_WORKER, site=world.here))
    assert client.get("/api/v1/sites/here/board").status_code == 200
    for slug in ("there", "elsewhere", "nowhere"):
        assert client.get(f"/api/v1/sites/{slug}/board").status_code == 404


def test_a_role_at_one_shelter_does_not_open_the_board_of_another(world):
    """Intake there and kitchen here must not become intake here."""
    from modules.access.models import RoleAssignment
    from testing import LONG_AGO

    user = world.staff(Role.INTAKE_WORKER, site=world.there)
    with rls.system():
        RoleAssignment.objects.create(
            staff=user,
            role=Role.KITCHEN_LEAD,
            organisation=world.ours,
            site=world.here,
            starts_at=LONG_AGO,
        )
    client = signed_in(user)
    assert client.get("/api/v1/sites/there/board").status_code == 200
    assert client.get("/api/v1/sites/here/board").status_code == 404


def test_other_shelters_show_only_a_name_and_a_number(world):
    world.bed(site=world.there)
    world.bed(site=world.elsewhere)
    world.guest("Hidden", site=world.there)
    answer = signed_in(world.staff(Role.INTAKE_WORKER)).get("/api/v1/sites/here/board")
    assert answer.json()["other_shelters"] == [{"name": "There", "protected": True, "free": 1}]
    assert "Hidden" not in answer.content.decode()
    assert "Elsewhere" not in answer.content.decode()


@pytest.mark.parametrize("role", [Role.KITCHEN_LEAD, Role.VOLUNTEER, Role.OUTREACH_WORKER])
def test_database_shows_no_beds_or_guests_to_roles_without_the_board(world, role):
    bed, guest = world.bed(), world.guest("Hidden")
    send(
        signed_in(world.staff(Role.INTAKE_WORKER)),
        "POST",
        "bed-holds",
        {"bed": bed.pk, "guest": guest.pk},
    )
    with rls.acting(load_actor(world.staff(role)).context()):
        for model in (Room, Bed, Allocation, WaitlistEntry, Guest, Household):
            assert model.objects.count() == 0, model


def test_database_shows_intake_only_their_own_shelter(world):
    world.bed(), world.bed(site=world.there)
    world.guest("Ours"), world.guest("Hidden", site=world.there)
    with rls.acting(load_actor(world.staff(Role.INTAKE_WORKER)).context()):
        assert Bed.objects.count() == Room.objects.count() == 1
        assert [guest.nickname for guest in Guest.objects.all()] == ["Ours"]


class TestAudit:
    def events(self, world):
        with rls.acting(load_actor(world.staff(Role.AUDITOR)).context()):
            return list(AuditEvent.objects.order_by("at", "id"))

    def test_every_change_is_recorded_with_the_guest(self, world):
        user = world.staff(Role.INTAKE_WORKER)
        client, guest = signed_in(user), world.guest()
        body = {"bed": world.bed().pk, "guest": guest.pk}
        held = send(client, "POST", "bed-holds", body).json()["id"]
        send(client, "POST", "stays", {"hold": held})
        send(client, "POST", f"stays/{held}/move", {"bed": world.bed("2").pk})
        found = {e.action: e for e in self.events(world) if e.guest_id}
        assert set(found) == {"bed_held", "checked_in", "guest_moved"}
        for event in found.values():
            assert (event.guest_id, event.staff_id) == (guest.pk, user.pk)
            assert event.site_id == world.here.pk

    def test_watching_the_board_is_recorded_once_per_person_for_a_while(self, world):
        for user in (world.staff(Role.INTAKE_WORKER), world.staff(Role.SHELTER_MANAGER)):
            client = signed_in(user)
            for _ in range(3):
                client.get("/api/v1/sites/here/board")
        seen = [e.staff_id for e in self.events(world) if e.action == "board_viewed"]
        assert len(seen) == len(set(seen)) == 2


def test_log_has_no_guest_names(world, caplog):
    client = signed_in(world.staff(Role.INTAKE_WORKER))
    guest = world.guest("Zebulon")
    bed = world.bed()
    for wanted in (bed.pk, bed.pk, "not-a-bed"):
        send(client, "POST", "bed-holds", {"bed": wanted, "guest": guest.pk})
    assert "Zebulon" not in caplog.text
    assert "Zebulon" not in json.dumps([str(record.__dict__) for record in caplog.records])
