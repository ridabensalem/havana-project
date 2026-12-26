import pytest

from modules.access.api import Role
from modules.beds.models import Bed, WaitlistEntry
from modules.core import rls
from testing import send, signed_in

LEAVING = {"destination": "not_said"}


def hold(client, bed, guest, **more):
    return send(client, "POST", "bed-holds", {"bed": bed.pk, "guest": guest.pk}, **more)


def check_in(client, held):
    return send(client, "POST", "stays", {"hold": held.json()["id"]})


def state(bed):
    with rls.system():
        return Bed.objects.get(pk=bed.pk).state


def test_a_hold_ends_after_15_minutes_without_any_job(world, intake, later):
    bed = world.bed()
    assert hold(intake, bed, world.guest()).status_code == 201
    later(minutes=14, seconds=59)
    assert hold(intake, bed, world.guest()).json()["code"] == "bed_taken"
    later(minutes=15)
    assert hold(intake, bed, world.guest()).status_code == 201


def test_checking_in_keeps_the_same_allocation(world, intake, later):
    held = hold(intake, world.bed(), world.guest())
    now = later(minutes=5)
    stay = check_in(intake, held)
    assert stay.status_code == 201
    assert stay.json()["id"] == held.json()["id"]
    [allocation] = world.allocations()
    assert (allocation.kind, allocation.period.lower, allocation.period.upper) == (
        "stay",
        now,
        None,
    )


def test_checking_in_after_the_hold_ended_works_while_the_bed_is_free(world, intake, later):
    held = hold(intake, world.bed(), world.guest())
    later(minutes=20)
    stay = check_in(intake, held)
    assert stay.status_code == 201
    assert stay.json()["id"] != held.json()["id"]


def test_checking_in_after_the_hold_ended_and_someone_else_took_the_bed(world, intake, later):
    bed = world.bed()
    held = hold(intake, bed, world.guest())
    later(minutes=20)
    assert hold(intake, bed, world.guest()).status_code == 201
    assert check_in(intake, held).json()["code"] == "bed_taken"


def test_a_released_hold_cannot_be_checked_in(world, intake):
    held = hold(intake, world.bed(), world.guest())
    for _ in range(2):
        path = f"bed-holds/{held.json()['id']}"
        assert send(intake, "DELETE", path).status_code == 204
    assert check_in(intake, held).json()["code"] == "hold_released"


def test_a_stay_cannot_be_released_or_checked_in_again(world, intake):
    held = hold(intake, world.bed(), world.guest())
    check_in(intake, held)
    assert check_in(intake, held).json()["code"] == "already_checked_in"
    answer = send(intake, "DELETE", f"bed-holds/{held.json()['id']}")
    assert answer.json()["code"] == "already_checked_in"


@pytest.mark.parametrize("bed_state", ["cleaning", "closed"])
def test_a_bed_that_is_closed_or_being_cleaned_is_refused(world, intake, bed_state):
    free = world.bed("1-02")
    answer = hold(intake, world.bed(state=bed_state), world.guest())
    assert answer.status_code == 409
    assert answer.json()["code"] == "bed_not_ready"
    details = answer.json()["details"]
    assert details["state"] == bed_state
    assert [option["bed"] for option in details["suggestions"]] == [str(free.pk)]
    assert world.allocations() == []


def test_suggestions_are_only_rooms_that_suit_the_guest(world, intake):
    bed = world.bed()
    hold(intake, bed, world.guest())
    world.bed("2-01", kind="women")
    world.bed("elsewhere", site=world.there)
    step_free = world.bed("5-01", kind="step_free")
    men = world.bed("1-02")
    answer = hold(intake, bed, world.guest(fits=["step_free", "men"]))
    offered = [option["bed"] for option in answer.json()["details"]["suggestions"]]
    assert offered == [str(men.pk), str(step_free.pk)], "the same kind of room comes first"


class TestSameKey:
    def test_repeating_a_request_creates_nothing_new(self, world, intake):
        bed, guest = world.bed(), world.guest()
        first = hold(intake, bed, guest, key="one")
        again = hold(intake, bed, guest, key="one")
        assert (again.status_code, again.json()) == (201, first.json())
        assert len(world.allocations()) == 1

    def test_the_same_key_with_another_body_is_refused(self, world, intake):
        hold(intake, world.bed("1"), world.guest(), key="one")
        answer = hold(intake, world.bed("2"), world.guest(), key="one")
        assert (answer.status_code, answer.json()["code"]) == (409, "key_used_before")

    def test_a_refused_request_may_be_tried_again(self, world, intake, later):
        bed, guest = world.bed(), world.guest()
        hold(intake, bed, world.guest())
        assert hold(intake, bed, guest, key="one").status_code == 409
        later(minutes=15)
        assert hold(intake, bed, guest, key="one").status_code == 201

    def test_the_key_of_someone_else_does_not_matter(self, world, intake):
        hold(intake, world.bed("1"), world.guest(), key="one")
        other = signed_in(world.staff(Role.INTAKE_WORKER))
        assert hold(other, world.bed("2"), world.guest(), key="one").status_code == 201

    def test_a_key_is_needed(self, world, intake):
        body = {"bed": str(world.bed().pk), "guest": str(world.guest().pk)}
        answer = intake.post("/api/v1/bed-holds", body, content_type="application/json")
        assert (answer.status_code, answer.json()["code"]) == (400, "key_needed")


def test_check_out_ends_the_stay_and_sends_the_bed_to_cleaning(world, intake, later):
    bed = world.bed()
    held = hold(intake, bed, world.guest())
    check_in(intake, held)
    now = later(hours=10)
    for _ in range(2):
        answer = send(intake, "POST", f"stays/{held.json()['id']}/check-out", LEAVING)
        assert answer.status_code == 200
    assert world.allocations()[0].period.upper == now
    assert state(bed) == "cleaning"
    assert hold(intake, bed, world.guest()).json()["code"] == "bed_not_ready"
    assert send(intake, "POST", f"beds/{bed.pk}/ready").status_code == 204
    assert hold(intake, bed, world.guest()).status_code == 201


def test_everything_works_while_the_demo_clock_stands_still(world, intake, later):
    bed, guest = world.bed(), world.guest()
    for _ in range(3):
        held = hold(intake, bed, guest)
        assert check_in(intake, held).status_code == 201
        out = send(intake, "POST", f"stays/{held.json()['id']}/check-out", LEAVING)
        assert out.status_code == 200
        assert send(intake, "POST", f"beds/{bed.pk}/ready").status_code == 204


def test_a_closed_bed_is_not_made_ready_by_mistake(world, intake):
    bed = world.bed(state="closed")
    answer = send(intake, "POST", f"beds/{bed.pk}/ready")
    assert (answer.status_code, answer.json()["code"]) == (409, "bed_closed")
    assert state(bed) == "closed"


class TestMove:
    def test_a_guest_who_stays_moves_and_the_old_bed_is_cleaned(self, world, intake, later):
        old, new = world.bed("1"), world.bed("2")
        held = hold(intake, old, world.guest())
        check_in(intake, held)
        now = later(hours=2)
        moved = send(intake, "POST", f"stays/{held.json()['id']}/move", {"bed": new.pk})
        assert moved.status_code == 201
        before, after = world.allocations()
        assert (before.bed_id, before.period.upper) == (old.pk, now)
        assert (after.bed_id, after.kind, after.period.lower) == (new.pk, "stay", now)
        assert after.period.upper is None
        assert (state(old), state(new)) == ("cleaning", "ready")

    def test_a_held_bed_is_changed_and_the_old_one_is_free_at_once(self, world, intake, later):
        old, new = world.bed("1"), world.bed("2")
        held = hold(intake, old, world.guest())
        moved = send(intake, "POST", f"bed-holds/{held.json()['id']}/move", {"bed": new.pk})
        assert moved.status_code == 201
        assert hold(intake, old, world.guest()).status_code == 201

    def test_a_refused_move_changes_nothing(self, world, intake):
        old, new = world.bed("1"), world.bed("2")
        held = hold(intake, old, world.guest())
        check_in(intake, held)
        hold(intake, new, world.guest())
        answer = send(intake, "POST", f"stays/{held.json()['id']}/move", {"bed": new.pk})
        assert answer.json()["code"] == "bed_taken"
        assert state(old) == "ready"
        stay = [a for a in world.allocations() if a.kind == "stay"]
        assert [(a.bed_id, a.period.upper) for a in stay] == [(old.pk, None)]


def test_checking_in_takes_the_guest_off_the_waiting_list(world, intake):
    held = hold(intake, world.bed(), world.guest())
    check_in(intake, held)
    with rls.system():
        assert not WaitlistEntry.objects.filter(closed_at=None).exists()


class TestOtherShelters:
    def test_a_bed_or_guest_of_another_shelter_is_not_found(self, world, intake):
        far_bed, far_guest = world.bed("9", site=world.there), world.guest(site=world.there)
        assert hold(intake, far_bed, world.guest()).status_code == 404
        assert hold(intake, world.bed(), far_guest).status_code == 404
        assert send(intake, "POST", f"beds/{far_bed.pk}/ready").status_code == 404
        there = signed_in(world.staff(Role.INTAKE_WORKER, site=world.there))
        held = hold(there, far_bed, far_guest).json()["id"]
        for method, path in [
            ("DELETE", f"bed-holds/{held}"),
            ("POST", f"stays/{held}/check-out"),
        ]:
            assert send(intake, method, path, LEAVING).status_code == 404
        assert send(intake, "POST", "stays", {"hold": held}).status_code == 404

    def test_a_guest_who_was_never_here_is_not_found(self, world, intake):
        assert hold(intake, world.bed(), world.guest(waiting=False)).status_code == 404


def test_exactly_one_guest_or_household_is_named(world, intake):
    body = {"bed": world.bed().pk}
    assert send(intake, "POST", "bed-holds", body).json()["code"] == "invalid"
