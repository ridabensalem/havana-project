"""Hard problem 1: many workers assign the last bed at the same moment."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.db import connection

from modules.access.api import Role
from testing import send, signed_in


def at_once(jobs):
    """Runs each job in its own thread and database connection, all starting together."""
    start = Barrier(len(jobs), timeout=60)

    def run(job):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_backend_pid()")
                backend = cursor.fetchone()[0]
            start.wait()
            return backend, job()
        finally:
            connection.close()

    with ThreadPoolExecutor(len(jobs)) as pool:
        results = list(pool.map(run, jobs))
    assert len({backend for backend, _ in results}) == len(jobs), "one connection each"
    return [answer for _, answer in results]


def test_proof_1_last_bed(committed_world):
    world = committed_world
    user = world.staff(Role.INTAKE_WORKER)
    bed = world.bed("1-01")
    others = {str(world.bed(f"1-{n:02}").pk) for n in range(2, 6)}
    guests = [world.guest() for _ in range(200)]
    first = signed_in(user)

    def hold(guest):
        client = signed_in_like(first)
        return lambda: send(client, "POST", "bed-holds", {"bed": bed.pk, "guest": guest.pk})

    answers = at_once([hold(guest) for guest in guests])

    assert Counter(answer.status_code for answer in answers) == {201: 1, 409: 199}
    assert len(world.allocations()) == 1
    for answer in answers:
        if answer.status_code == 409:
            body = answer.json()
            assert body["code"] == "bed_taken"
            offered = {option["bed"] for option in body["details"]["suggestions"]}
            assert len(offered) == 3
            assert offered <= others


def test_one_guest_cannot_get_two_beds_at_once(committed_world):
    world = committed_world
    first = signed_in(world.staff(Role.INTAKE_WORKER))
    guest = world.guest()
    beds = [world.bed(f"1-{n:02}") for n in range(20)]

    def hold(bed):
        client = signed_in_like(first)
        return lambda: send(client, "POST", "bed-holds", {"bed": bed.pk, "guest": guest.pk})

    answers = at_once([hold(bed) for bed in beds])
    assert Counter(answer.status_code for answer in answers) == {201: 1, 409: 19}
    assert {a.json()["code"] for a in answers if a.status_code == 409} == {"guest_has_bed"}
    assert len(world.allocations()) == 1


def test_the_same_request_sent_twice_at_once_holds_one_bed(committed_world):
    world = committed_world
    first = signed_in(world.staff(Role.INTAKE_WORKER))
    body = {"bed": world.bed().pk, "guest": world.guest().pk}

    def hold(client):
        return lambda: send(client, "POST", "bed-holds", body, key="the-same-key")

    answers = at_once([hold(signed_in_like(first)) for _ in range(10)])
    assert {answer.status_code for answer in answers} == {201}
    assert len({answer.json()["id"] for answer in answers}) == 1
    assert len(world.allocations()) == 1


def test_two_guests_who_swap_beds_at_once_do_not_block_each_other(committed_world):
    """Both moves are refused, because both beds are taken. Neither waits for ever."""
    world = committed_world
    first = signed_in(world.staff(Role.INTAKE_WORKER))
    beds = [world.bed("1-01"), world.bed("1-02")]
    holds = [
        send(first, "POST", "bed-holds", {"bed": bed.pk, "guest": world.guest().pk}).json()
        for bed in beds
    ]

    def move(hold, bed):
        client = signed_in_like(first)
        return lambda: send(client, "POST", f"bed-holds/{hold['id']}/move", {"bed": bed.pk})

    answers = at_once([move(holds[0], beds[1]), move(holds[1], beds[0])])
    assert [answer.json()["code"] for answer in answers] == ["bed_taken", "bed_taken"]


def signed_in_like(client):
    copy = type(client)(headers={"x-forwarded-for": "203.0.113.5"})
    copy.cookies = client.cookies
    return copy


@pytest.mark.parametrize("same", ["bed", "guest"])
def test_database_itself_refuses_overlapping_allocations(world, same):
    from datetime import timedelta

    from django.db import IntegrityError, transaction
    from django.db.backends.postgresql.psycopg_any import DateTimeTZRange

    from modules.beds.models import Allocation
    from modules.core import clock, rls

    beds, guests = [world.bed("1"), world.bed("2")], [world.guest(), world.guest()]
    now = clock.now()

    def allocate(n, start, **more):
        Allocation.objects.create(
            bed=beds[0 if same == "bed" else n],
            guest=guests[0 if same == "guest" else n],
            kind="stay",
            period=DateTimeTZRange(now + timedelta(hours=start), now + timedelta(hours=start + 2)),
            **more,
        )

    with rls.system():
        allocate(0, 0)
        with pytest.raises(IntegrityError, match="exclusion constraint"), transaction.atomic():
            allocate(1, 1)
        allocate(1, 1, cancelled_at=now)
        allocate(1, 2)
