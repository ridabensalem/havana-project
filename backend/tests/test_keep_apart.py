"""Two guests who never sleep in one room. Staff learn which room, never who or why."""

import pytest
from django.core.management import CommandError, call_command

from modules.access.api import load_actor
from modules.access.models import AuditEvent, Role
from modules.beds.models import WaitlistEntry
from modules.core import rls
from modules.core.errors import ApiError
from modules.guests.api import keep_apart, kept_apart, merge
from modules.guests.models import Guest, Household, KeptApart
from testing import send, signed_in

BOARD = "/api/v1/sites/here/board"


@pytest.fixture
def dana(world):
    return signed_in(world.staff(Role.INTAKE_WORKER))


@pytest.fixture
def two_rooms(world):
    """Kofi sleeps in the first room. Both rooms have a free bed for men."""
    from modules.beds.models import Bed, Room

    kofi = world.stay("Kofi", world.bed("1-01"))
    world.bed("1-02")
    with rls.system():
        other = Room.objects.create(site=world.here, name="Room 9", kind="men")
        Bed.objects.create(room=other, label="9-01")
    return kofi


def offers(client):
    return {room["name"]: room["offer"] for room in client.get(BOARD).json()["rooms"]}


def suggested(client, guest):
    form = {"site": "here", "guest": guest.pk, "nickname": guest.nickname, "fits": ["men"]}
    return send(client, "POST", "bed-suggestions", form).json()["suggestions"]


def test_the_room_is_left_out_of_the_suggestions_and_named_once(world, two_rooms, dana):
    sami = world.guest("Sami")
    assert len(suggested(dana, sami)) == 2
    keep_apart(two_rooms.pk, sami.pk)
    [only] = suggested(dana, sami)
    assert only["room"] == "Room 9"
    assert {"code": "room_left_out", "value": "Room for men"} in only["bad"]
    assert "Kofi" not in str(only)


def test_the_bed_board_does_not_offer_that_room(world, two_rooms, dana):
    sami, joel = world.guest("Sami"), world.guest("Joel")
    keep_apart(sami.pk, two_rooms.pk)
    found = offers(dana)
    assert found["Room for men"] == [str(joel.pk)]
    # They came at the same moment, so their order is chance.
    assert set(found["Room 9"]) == {str(sami.pk), str(joel.pk)}


def test_what_counts_for_one_counts_for_the_family(world, two_rooms, dana):
    sami, brother = world.guest("Sami"), world.guest("Brother")
    with rls.system():
        home = Household.objects.create(organisation=world.ours, name="Sami", adults=2)
        Guest.objects.filter(pk__in=[sami.pk, brother.pk]).update(household=home)
        keep_apart(two_rooms.pk, brother.pk)
        assert two_rooms.pk in kept_apart([sami.pk])[sami.pk]
        assert two_rooms.pk in kept_apart([home.pk])[home.pk]
        assert {sami.pk, brother.pk, home.pk} == kept_apart([two_rooms.pk])[two_rooms.pk]
    assert offers(dana)["Room for men"] == []


def test_another_shelter_is_left_out_without_a_word(world, two_rooms, dana):
    """Naming the room would tell that someone sleeps there."""
    from modules.access.models import Site

    with rls.system():
        linden = Site.objects.create(organisation=world.ours, slug="linden", name="Linden")
    far = world.stay("Far", world.bed("L-1", site=linden))
    world.bed("L-2", site=linden)
    sami = world.guest("Sami")
    assert any(item["elsewhere"] for item in suggested(dana, sami))
    keep_apart(far.pk, sami.pk)
    found = suggested(dana, sami)
    assert found
    assert not any(item["elsewhere"] for item in found)
    assert "room_left_out" not in str(found)


def test_a_merge_takes_it_along_and_undo_gives_it_back(world, two_rooms, dana):
    old, new = world.guest("Sami", waiting=False), world.guest("Samy")
    keep_apart(new.pk, two_rooms.pk)
    done = merge(kept_id=old.pk, merged_id=new.pk, site_id=world.here.pk, staff_id=None)
    with rls.system():
        assert two_rooms.pk in kept_apart([old.pk])[old.pk]
    assert send(dana, "DELETE", f"merges/{done}").status_code == 204
    with rls.system():
        assert kept_apart([old.pk])[old.pk] == set()
        assert two_rooms.pk in kept_apart([new.pk])[new.pk]


def test_two_guests_who_are_kept_apart_are_not_one_person(world):
    one, other = world.guest("Sami"), world.guest("Samy")
    keep_apart(one.pk, other.pk)
    with pytest.raises(ApiError):
        merge(kept_id=one.pk, merged_id=other.pk, site_id=world.here.pk, staff_id=None)


class TestCommand:
    def test_it_takes_beds_and_repeating_changes_nothing(self, world, two_rooms):
        joel = world.stay("Joel", world.bed("1-03"))
        for _ in range(2):
            call_command("keep_apart", "here", "1-01", "1-03")
        with rls.system():
            [pair] = KeptApart.objects.all()
            assert {pair.one_id, pair.other_id} == {two_rooms.pk, joel.pk}
        with rls.acting(load_actor(world.staff(Role.AUDITOR)).context()):
            assert AuditEvent.objects.filter(action="keep_apart_set").count() == 4
        call_command("keep_apart", "here", "1-03", "1-01", "--end")
        with rls.system():
            assert not KeptApart.objects.exists()

    @pytest.mark.parametrize("beds", [("1-01", "1-02"), ("1-01", "1-01"), ("nothing", "1-01")])
    def test_it_says_what_is_wrong(self, two_rooms, beds):
        with pytest.raises(CommandError):
            call_command("keep_apart", "here", *beds)


def test_someone_who_needs_no_stairs_is_first_for_that_bed_and_the_board_says_why(world, dana):
    joel, tess = world.guest("Joel", fits=["men", "step_free"]), world.guest("Tess")
    world.bed("5-01", kind="step_free")
    world.bed("1-01")
    with rls.system():
        Guest.objects.filter(pk=tess.pk).update(needs=["step_free"])
        WaitlistEntry.objects.filter(guest=tess).update(source="waiting_list")
    assert offers(dana) == {
        "Room for men": [str(joel.pk), str(tess.pk)],
        "Room for step_free": [str(tess.pk), str(joel.pk)],
    }
    waiting = dana.get(BOARD).json()["waiting"]
    assert {item["who"]["name"]: item["needs_no_stairs"] for item in waiting} == {
        "Joel": False,
        "Tess": True,
    }
