"""Outreach without a connection. A phone may send its queue late, twice or in another order."""

import random
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from itertools import permutations
from uuid import uuid4

import pytest
from django.db import connection

from modules.access.api import Role
from modules.beds.models import Allocation, WaitlistEntry
from modules.core import clock, rls
from modules.guests.models import Guest
from modules.outreach.models import BedAsk, Contact, SyncAction, Team, TeamMember
from testing import send, signed_in


def join(user, name="Team Station", organisation=None):
    with rls.system():
        team, _ = Team.objects.get_or_create(
            organisation=organisation or user.assignments.first().organisation, name=name
        )
        TeamMember.objects.update_or_create(staff_id=user.pk, defaults={"team": team})
    return team


class Phone:
    """What the outreach app does, without a screen. It keeps a queue until it is answered."""

    def __init__(self, world, user=None, team="Team Station"):
        self.user = user or world.staff(Role.OUTREACH_WORKER)
        self.team = join(self.user, team)
        self.client = signed_in(self.user)
        self.number = 0
        self.unsent = {}
        self.seen = {}

    def write(self, contact=None, **values):
        contact = contact or str(uuid4())
        self.number += 1
        action = {
            "id": str(uuid4()),
            "kind": "contact",
            "number": self.number,
            "at": clock.now().isoformat(),
            "contact": contact,
            "base": self.seen.get(contact),
            "before": list(self.unsent.get(contact, [])),
            "name": "Invented",
            "place": "Old harbour",
            "gave": [],
            "wants_bed": False,
            "met_at": clock.now().isoformat(),
            **values,
        }
        self.unsent.setdefault(contact, []).append(action["id"])
        return action

    def post(self, *actions):
        body = {"staff": self.user.pk, "actions": actions}
        return send(self.client, "POST", "sync/actions", body)

    def send(self, *actions):
        answer = self.post(*actions)
        assert answer.status_code == 200, answer.content
        self.tonight = {row["id"]: row for row in answer.json()["tonight"]["contacts"]}
        for row in self.tonight.values():
            self.seen[row["id"]] = row["version"]
        for result in answer.json()["results"]:
            if result["result"] in ("applied", "already_applied"):
                for ids in self.unsent.values():
                    if result["id"] in ids:
                        ids.remove(result["id"])
        return [row["result"] for row in answer.json()["results"]]

    def sees(self, contact):
        answer = self.client.get("/api/v1/outreach/tonight")
        assert answer.status_code == 200, answer.content
        rows = {row["id"]: row for row in answer.json()["contacts"]}
        return rows.get(contact)


def rows(model, **filters):
    with rls.system():
        return list(model.objects.filter(**filters))


@pytest.fixture
def phone(world):
    return Phone(world)


def a_shift(phone):
    """Two people. The first is written down, corrected, and then asks for a bed."""
    first = phone.write(name="One")
    better = phone.write(first["contact"], name="One, better", place="Mill bridge")
    asks = phone.write(
        first["contact"],
        name="One, better",
        place="Mill bridge",
        gave=["blanket"],
        wants_bed=True,
    )
    second = phone.write(name="Two", gave=["hot_drink"])
    return [first, better, asks, second]


def check_the_shift(queue):
    first, _, asks, second = queue
    one, two = (rows(Contact, pk=item["contact"])[0] for item in (first, second))
    assert (one.name, one.place, one.gave) == ("One, better", "Mill bridge", ["blanket"])
    assert (one.wants_bed, str(one.version)) == (True, asks["id"])
    assert (two.name, two.gave, two.wants_bed) == ("Two", ["hot_drink"], False)
    history = {str(row.pk) for row in rows(SyncAction, contact__in=[one.pk, two.pk])}
    assert history == {item["id"] for item in queue}, "every action is kept once"
    assert len(rows(WaitlistEntry, guest_id=one.guest_id)) == 1, "one request, not several"
    assert two.guest_id is None, "someone who wants no bed gets no guest record"


def in_parts(queue, cuts):
    return [queue[start:end] for start, end in zip((0, *cuts), (*cuts, len(queue)), strict=True)]


@pytest.mark.parametrize("order", list(permutations(range(4))))
def test_proof_2_offline_sync(world, phone, order):
    """Repeating, reordering and splitting the queue loses nothing and duplicates nothing."""
    for cuts in [(), (1,), (2,), (3,), (1, 2, 3)]:
        queue = a_shift(phone)
        shuffled = [queue[place] for place in order]
        for part in in_parts(shuffled, cuts):
            assert set(phone.send(*part)) == {"applied"}
            assert set(phone.send(*part)) == {"already_applied"}, "the answer was lost"
        assert set(phone.send(*queue)) == {"already_applied"}
        check_the_shift(queue)
    assert len(rows(Contact)) == 10
    assert len(rows(Guest)) == 5


@pytest.mark.parametrize("seed", range(12))
def test_proof_2_offline_sync_long_shift(world, phone, seed):
    """A long queue, cut, mixed and repeated by chance."""
    luck = random.Random(seed)  # noqa: S311 Not a secret.
    queue, last = [], {}
    for _ in range(25):
        known = luck.choice([None, *last]) if last else None
        action = phone.write(
            known, name=f"Name {luck.random()}", place="Here", wants_bed=luck.random() < 0.5
        )
        queue.append(action)
        last[action["contact"]] = action
    mixed = queue + luck.choices(queue, k=15)
    luck.shuffle(mixed)
    while mixed:
        size = luck.randint(1, 8)
        assert set(phone.send(*mixed[:size])) <= {"applied", "already_applied"}
        mixed = mixed[size:]
    contacts = {str(row.pk): row for row in rows(Contact)}
    assert set(contacts) == set(last)
    for contact, action in last.items():
        row = contacts[contact]
        assert (row.name, row.wants_bed) == (action["name"], action["wants_bed"])
        waits = rows(WaitlistEntry, guest_id=row.guest_id, closed_at=None) if row.guest_id else []
        assert len(waits) == action["wants_bed"]
    assert {str(row.pk) for row in rows(SyncAction)} == {item["id"] for item in queue}


def test_the_same_queue_at_the_same_moment(committed_world):
    """The phone sends again while the first try is still on its way."""
    phone = Phone(committed_world)
    queue = a_shift(phone)

    def post(_):
        try:
            client = signed_in(phone.user)
            return send(
                client, "POST", "sync/actions", {"staff": phone.user.pk, "actions": queue}
            ).status_code
        finally:
            connection.close()

    with ThreadPoolExecutor(6) as pool:
        assert set(pool.map(post, range(6))) == {200}
    check_the_shift(queue)
    assert len(rows(Guest)) == 1


class TestTwoPhones:
    @pytest.fixture
    def other(self, world):
        return Phone(world)

    @pytest.fixture
    def changed_twice(self, phone, other):
        """Both phones know the contact. Both change it before they see the other's change."""
        first = phone.write(name="Invented")
        phone.send(first)
        contact = first["contact"]
        other.send()
        theirs = other.write(contact, place="Ticket hall")
        mine = phone.write(contact, place="North door")
        assert other.send(theirs) == ["applied"]
        return contact, mine, theirs

    def test_a_person_sees_the_conflict_and_nothing_is_lost(self, phone, other, changed_twice):
        contact, mine, theirs = changed_twice
        answer = phone.post(mine).json()
        [result] = answer["results"]
        assert result["result"] == "conflict"
        assert result["current"]["place"] == "Ticket hall"
        assert result["current"]["version"] == theirs["id"]
        assert result["current"]["changed_by"] == other.user.name
        assert result["current"]["changed_by_team"] == "Team Station"
        assert rows(Contact, pk=contact)[0].place == "Ticket hall", "nothing is overwritten"
        kept = rows(SyncAction, pk=mine["id"])[0]
        assert (kept.place, kept.result) == ("North door", "conflict")

    def test_asking_again_gives_the_conflict_again(self, phone, changed_twice):
        _, mine, _ = changed_twice
        assert [phone.send(mine), phone.send(mine)] == [["conflict"], ["conflict"]]
        assert len(rows(SyncAction, pk=mine["id"])) == 1

    @pytest.mark.parametrize("place", ["North door", "Ticket hall"])
    def test_the_choice_of_a_person_counts(self, phone, changed_twice, place):
        contact, mine, _ = changed_twice
        phone.send(mine)
        choice = phone.write(contact, place=place)
        assert phone.send(choice) == ["applied"]
        assert rows(Contact, pk=contact)[0].place == place
        assert phone.send(mine) == ["already_applied"], "it is settled now"
        assert len(rows(SyncAction, contact_id=contact)) == 4

    def test_a_third_change_before_the_choice_is_a_new_conflict(self, phone, other, changed_twice):
        contact, mine, _ = changed_twice
        phone.send(mine)
        choice = phone.write(contact, place="North door")
        assert other.send(other.write(contact, place="Car park")) == ["applied"]
        assert phone.send(choice) == ["conflict"]
        assert rows(Contact, pk=contact)[0].place == "Car park"

    def test_a_later_change_does_not_hide_the_conflict(self, phone, changed_twice):
        """The worker goes on offline, on top of a change that turns out to be a conflict."""
        contact, mine, _ = changed_twice
        more = phone.write(contact, place="North door", gave=["socks"])
        assert phone.send(mine, more) == ["conflict", "conflict"]
        assert phone.send(mine) == ["already_applied"], "the later one includes it"
        assert rows(Contact, pk=contact)[0].place == "Ticket hall"

    def test_a_bed_in_a_conflict_is_not_asked_for_yet(self, phone, changed_twice):
        contact, *_ = changed_twice
        wants = phone.write(contact, wants_bed=True)
        assert phone.send(wants) == ["conflict"]
        assert rows(WaitlistEntry) == []
        assert phone.sees(contact)["bed"]["status"] == "not_wanted"


def site_client(world, role=Role.INTAKE_WORKER, site=None):
    return signed_in(world.staff(role, site=site))


def hold(world, contact, label="1-01", site=None, client=None):
    bed = world.bed(label, site=site)
    guest = rows(Contact, pk=contact)[0].guest_id
    client = client or site_client(world, site=site)
    answer = send(client, "POST", "bed-holds", {"bed": bed.pk, "guest": guest})
    assert answer.status_code == 201, answer.content
    return client, answer.json()


class TestABedRequest:
    """Only an answer from the server can confirm it."""

    @pytest.fixture
    def contact(self, phone):
        action = phone.write(wants_bed=True)
        phone.send(action)
        return action["contact"]

    def test_sending_it_confirms_nothing(self, phone, contact):
        assert phone.tonight[contact]["bed"] == {
            "status": "sent",
            "site": None,
            "label": None,
            "until": None,
            "asked_at": phone.tonight[contact]["bed"]["asked_at"],
        }

    @pytest.mark.parametrize("field", ["bed", "status", "guest", "confirmed", "result", "version"])
    def test_a_phone_cannot_say_that_it_is_confirmed(self, world, phone, field):
        world.bed("1-01")
        guest = str(world.guest().pk)
        value = {"status": "confirmed", "site": "Here", "label": "1-01"}
        lie = {"bed": value, "guest": guest}.get(field, "confirmed")
        action = phone.write(wants_bed=True, **{field: lie})
        phone.send(action)
        assert phone.sees(action["contact"])["bed"]["status"] == "sent"
        assert str(rows(Contact, pk=action["contact"])[0].guest_id) != guest
        assert rows(Allocation) == []

    def test_holding_a_bed_confirms_it_for_an_hour(self, world, phone, contact):
        _, held = hold(world, contact)
        bed = phone.sees(contact)["bed"]
        assert (bed["status"], bed["site"], bed["label"]) == ("confirmed", "Here", "1-01")
        assert bed["until"] == held["ends_at"]
        [row] = rows(Allocation)
        assert row.period.upper - row.period.lower == timedelta(hours=1)

    def test_other_guests_keep_fifteen_minutes(self, world):
        bed, guest = world.bed("1-01"), world.guest()
        body = {"bed": bed.pk, "guest": guest.pk}
        send(site_client(world), "POST", "bed-holds", body)
        [row] = rows(Allocation)
        assert row.period.upper - row.period.lower == timedelta(minutes=15)

    def test_after_check_in_there_is_no_end(self, world, phone, contact):
        client, held = hold(world, contact)
        assert send(client, "POST", "stays", {"hold": held["id"]}).status_code == 201
        bed = phone.sees(contact)["bed"]
        assert (bed["status"], bed["until"]) == ("confirmed", None)

    def test_a_hold_that_ran_out_is_not_confirmed(self, world, phone, contact, monkeypatch):
        _, held = hold(world, contact)
        later = clock.now() + timedelta(minutes=61)
        monkeypatch.setattr(clock, "now", lambda: later)
        bed = phone.sees(contact)["bed"]
        assert (bed["status"], bed["until"]) == ("lapsed", held["ends_at"])

    def test_a_released_hold_is_not_confirmed(self, world, phone, contact):
        client, held = hold(world, contact)
        send(client, "DELETE", f"bed-holds/{held['id']}")
        bed = phone.sees(contact)["bed"]
        assert (bed["status"], bed["until"]) == ("lapsed", None)

    def test_asking_again_after_it_lapsed(self, world, phone, contact):
        client, held = hold(world, contact)
        send(client, "DELETE", f"bed-holds/{held['id']}")
        again = {"id": str(uuid4()), "kind": "ask_again", "contact": contact, "number": 9}
        again["at"] = clock.now().isoformat()
        assert phone.send(again) == ["applied"]
        assert phone.tonight[contact]["bed"]["status"] == "sent"
        assert phone.send(again) == ["already_applied"]
        assert len(rows(WaitlistEntry, closed_at=None)) == 1

    def test_no_from_every_shelter_is_a_no(self, world, phone, contact):
        [ask] = rows(BedAsk)
        client = site_client(world)
        address = f"outreach/requests/{ask.pk}/no-bed"
        assert send(client, "POST", address).status_code == 204
        assert send(client, "POST", address).status_code == 204, "twice is harmless"
        assert phone.sees(contact)["bed"]["status"] == "declined"
        assert client.get("/api/v1/sites/here/board").json()["waiting"] == []

    def test_no_from_one_of_two_shelters_is_not_a_no(self, world, phone):
        with rls.system():
            world.there.protected = False
            world.there.save()
        action = phone.write(wants_bed=True)
        phone.send(action)
        here, there = (rows(BedAsk, site=site)[0] for site in (world.here, world.there))
        send(site_client(world), "POST", f"outreach/requests/{here.pk}/no-bed")
        assert phone.sees(action["contact"])["bed"]["status"] == "sent"
        other = site_client(world, site=world.there)
        send(other, "POST", f"outreach/requests/{there.pk}/no-bed")
        assert phone.sees(action["contact"])["bed"]["status"] == "declined"

    def test_they_do_not_want_it_any_more(self, world, phone, contact):
        assert phone.send(phone.write(contact, wants_bed=False)) == ["applied"]
        assert phone.tonight[contact]["bed"]["status"] == "not_wanted"
        assert rows(WaitlistEntry, closed_at=None) == []
        phone.send(phone.write(contact, wants_bed=True))
        assert phone.tonight[contact]["bed"]["status"] == "sent"
        assert len(rows(Guest)) == 1

    def test_two_shelters_cannot_both_hold_a_bed(self, world, phone):
        with rls.system():
            world.there.protected = False
            world.there.save()
        action = phone.write(wants_bed=True)
        phone.send(action)
        hold(world, action["contact"])
        bed = world.bed("2-01", site=world.there)
        guest = rows(Contact)[0].guest_id
        other = site_client(world, site=world.there)
        answer = send(other, "POST", "bed-holds", {"bed": bed.pk, "guest": guest})
        assert (answer.status_code, answer.json()["code"]) == (409, "guest_has_bed")


class TestWhatTheDeskSees:
    REQUESTS = "/api/v1/outreach/requests"

    def test_the_request_and_the_guest_in_the_list(self, world, phone):
        phone.send(phone.write(name="Red scarf", place="Bus station", wants_bed=True))
        client = site_client(world)
        [request] = client.get(self.REQUESTS).json()["requests"]
        assert (request["team"], request["name"]) == ("Team Station", "Red scarf")
        assert request["place"] == "Bus station"
        [waiting] = client.get("/api/v1/sites/here/board").json()["waiting"]
        assert (waiting["who"]["name"], waiting["source"]) == ("Red scarf", "outreach")
        hold(world, rows(Contact)[0].pk, client=client)
        assert client.get(self.REQUESTS).json()["requests"] == []

    def test_a_better_name_reaches_the_desk(self, world, phone):
        action = phone.write(name="Red scarf", wants_bed=True)
        phone.send(action)
        phone.send(phone.write(action["contact"], name="Ines", place="Here", wants_bed=True))
        [request] = site_client(world).get(self.REQUESTS).json()["requests"]
        assert (request["name"], request["place"]) == ("Ines", "Here")

    def test_a_name_that_the_desk_wrote_stays(self, world, phone):
        action = phone.write(name="Red scarf", wants_bed=True)
        phone.send(action)
        with rls.system():
            Guest.objects.update(nickname="Written at the desk")
        phone.send(phone.write(action["contact"], name="Ines", wants_bed=True))
        assert rows(Guest)[0].nickname == "Written at the desk"

    def test_a_protected_shelter_is_not_asked(self, world, phone):
        phone.send(phone.write(wants_bed=True))
        assert [ask.site_id for ask in rows(BedAsk)] == [world.here.pk]
        assert [entry.site_id for entry in rows(WaitlistEntry)] == [world.here.pk]
        client = site_client(world, Role.SHELTER_MANAGER, world.there)
        assert client.get(self.REQUESTS).json()["requests"] == []

    def test_another_shelter_cannot_answer_for_this_one(self, world, phone):
        phone.send(phone.write(wants_bed=True))
        [ask] = rows(BedAsk)
        client = site_client(world, site=world.there)
        assert send(client, "POST", f"outreach/requests/{ask.pk}/no-bed").status_code == 404
        assert rows(BedAsk)[0].declined_at is None

    def test_a_wait_counts_only_where_the_guest_got_a_bed(self, world, phone, monkeypatch):
        from modules.access.api import other_sites
        from modules.beds.nights import nights

        with rls.system():
            world.there.protected = False
            world.there.save()
        action = phone.write(wants_bed=True)
        phone.send(action)
        now = clock.now()
        monkeypatch.setattr(clock, "now", lambda: now + timedelta(minutes=20))
        client, held = hold(world, action["contact"])
        send(client, "POST", "stays", {"hold": held["id"]})
        [there] = [item for item in other_sites(str(world.here.pk)) if item.slug == "there"]
        [here] = [item for item in other_sites(str(world.there.pk)) if item.slug == "here"]
        day = now.date()
        with rls.system():
            found = [
                sum((night.waits for night in nights(site, *span).values()), ())
                for site, span in (
                    (here, (day - timedelta(1), day)),
                    (there, (day - timedelta(1), day)),
                )
            ]
        assert found == [(20,), ()]


class TestWhoSeesAContact:
    def test_the_team_shares_and_another_team_does_not(self, world, phone):
        action = phone.write()
        phone.send(action)
        assert Phone(world).sees(action["contact"])
        assert Phone(world, team="Team North").sees(action["contact"]) is None

    def test_the_team_that_gives_a_ride(self, world, phone):
        action = phone.write(wants_bed=True)
        phone.send(action)
        north = Phone(world, team="Team North")
        with rls.system():
            Contact.objects.update(ride_with=north.team, ride_at=clock.now())
        assert north.sees(action["contact"])["ride"]["team"] == "Team North"

    def test_the_id_of_a_stranger_tells_nothing(self, world, phone):
        action = phone.write(name="Invented")
        phone.send(action)
        theirs = world.staff(Role.OUTREACH_WORKER, organisation=world.theirs)
        stranger = Phone(world, theirs)
        for attempt in (
            stranger.write(action["contact"], name="Other"),
            {**stranger.write(name="Other"), "id": action["id"]},
        ):
            body = {"staff": theirs.pk, "actions": [attempt]}
            [result] = send(stranger.client, "POST", "sync/actions", body).json()["results"]
            assert (result["result"], result["current"]) == ("rejected", None)
            assert result["problem"] == "not_yours"
        assert [row.name for row in rows(Contact)] == ["Invented"]

    def test_only_the_last_day(self, world, phone, monkeypatch):
        action = phone.write()
        phone.send(action)
        later = clock.now() + timedelta(hours=25)
        monkeypatch.setattr(clock, "now", lambda: later)
        assert phone.sees(action["contact"]) is None

    def test_someone_without_a_team_sees_their_own(self, world):
        phone = Phone(world)
        with rls.system():
            TeamMember.objects.all().delete()
        action = phone.write()
        phone.send(action)
        assert phone.sees(action["contact"])["version"] == action["id"]
        assert phone.client.get("/api/v1/outreach/tonight").json()["team"] is None

    def test_no_bed_at_a_protected_shelter_is_told(self, world, phone):
        action = phone.write(wants_bed=True)
        phone.send(action)
        guest = rows(Contact)[0].guest_id
        bed = world.bed("9-01", site=world.there)
        with rls.system():
            from django.db.backends.postgresql.psycopg_any import DateTimeTZRange

            Allocation.objects.create(
                bed=bed, guest_id=guest, kind="stay", period=DateTimeTZRange(clock.now(), None)
            )
        answer = phone.client.get("/api/v1/outreach/tonight").content.decode()
        assert "There" not in answer
        assert "9-01" not in answer


def test_records_of_someone_else_are_not_saved_under_my_name(world, phone):
    """Two workers share a phone. The first one left unsent records on it."""
    me = Phone(world)
    body = {"staff": phone.user.pk, "actions": [phone.write()]}
    answer = send(me.client, "POST", "sync/actions", body)
    assert (answer.status_code, answer.json()["code"]) == (409, "someone_else")
    assert rows(Contact) == []


class TestARecordThatIsNotAccepted:
    @pytest.mark.parametrize(
        ("wrong", "problem"),
        [
            ({"place": " "}, "place_missing"),
            ({"name": ""}, "name_missing"),
            ({"name": "x" * 81}, "too_long"),
            ({"gave": ["gold"]}, "not_understood"),
            ({"kind": "dance"}, "not_understood"),
            ({"contact": "nobody"}, "not_understood"),
        ],
    )
    def test_the_others_are_still_saved(self, phone, wrong, problem):
        good, bad, also_good = phone.write(), phone.write(**wrong), phone.write()
        answer = send(
            phone.client,
            "POST",
            "sync/actions",
            {"staff": phone.user.pk, "actions": [good, bad, also_good]},
        )
        results = answer.json()["results"]
        assert [row["result"] for row in results] == ["applied", "rejected", "applied"]
        assert (results[1]["problem"], results[1]["id"]) == (problem, bad["id"])
        assert len(rows(Contact)) == 2

    def test_a_better_version_is_accepted(self, phone):
        bad = phone.write(place="")
        phone.send(bad)
        better = phone.write(bad["contact"])
        assert phone.send(better) == ["applied"]

    def test_a_batch_that_is_too_large(self, phone):
        answer = send(
            phone.client,
            "POST",
            "sync/actions",
            {"staff": phone.user.pk, "actions": [phone.write()] * 51},
        )
        assert (answer.status_code, answer.json()["code"]) == (400, "invalid")

    def test_a_clock_in_the_future_is_not_believed(self, phone):
        late = (clock.now() + timedelta(days=400)).isoformat()
        action = phone.write(met_at=late, at=late)
        phone.send(action)
        assert rows(Contact)[0].met_at <= clock.now()


def test_no_guest_details_in_the_log(world, phone, caplog):
    phone.send(phone.write(name="Secretname", place="Secretplace", wants_bed=True))
    phone.send(phone.write(name="Secretname", place=""))
    assert "Secret" not in caplog.text


def test_deleting_a_guest_deletes_what_outreach_wrote(world, phone):
    action = phone.write(name="Invented", wants_bed=True)
    phone.send(action)
    guest = rows(Contact)[0].guest_id
    manager = site_client(world, Role.SHELTER_MANAGER)
    copy = send(manager, "POST", f"sites/here/guest-data/{guest}/copy").json()
    assert [row["place"] for row in copy["met"]] == ["Old harbour"]
    body = {"name": "Invented", "asked": True}
    assert send(manager, "POST", f"sites/here/guest-data/{guest}/delete", body).status_code == 204
    assert [rows(model) for model in (Contact, SyncAction, BedAsk, Guest)] == [[], [], [], []]


def test_old_contacts_without_a_guest_are_deleted(world, phone, monkeypatch):
    from modules.access.api import organisations
    from modules.records import keeping

    phone.send(phone.write())
    now = clock.now()
    for days, left in ((60, 1), (100, 0)):
        monkeypatch.setattr(clock, "now", lambda days=days: now + timedelta(days=days))
        with rls.system():
            sites = organisations()[str(world.ours.pk)]
        keeping.clean_up(str(world.ours.pk), sites)
        assert len(rows(Contact)) == left


def test_the_demo_evening_is_the_one_of_the_design(db, client, settings):
    settings.DEMO_MODE, settings.DEMO_CLOCK = True, "frozen"
    client.post("/api/v1/demo/reset")
    client.post("/api/v1/demo/login", {"persona": "samir"}, content_type="application/json")
    tonight = client.get("/api/v1/outreach/tonight").json()
    assert tonight["demo_worker"] is True
    assert (tonight["team"], tonight["plan"]["lowest_temperature"]) == ("Team Station", -7.0)
    emre, pavel = tonight["contacts"]
    assert (emre["name"], emre["bed"]["status"]) == ("Emre", "sent")
    assert emre["ride"] == {"team": "Team North", "at": "2026-12-25T19:10:00Z"}
    assert (pavel["name"], pavel["bed"]["status"]) == ("Pavel", "confirmed")
    assert (pavel["bed"]["site"], pavel["bed"]["label"]) == ("Harbour Street", "1-03")


def test_linking_two_guest_records_keeps_the_answer(world, phone):
    """The desk finds out that the guest is someone they know."""
    from modules.guests import api as guests

    action = phone.write(wants_bed=True)
    phone.send(action)
    new, known = rows(Contact)[0].guest_id, world.guest("Known")
    guests.merge(kept_id=known.pk, merged_id=new, site_id=world.here.pk, staff_id=None)
    hold(world, action["contact"])
    assert phone.sees(action["contact"])["bed"]["status"] == "confirmed"


class TestRowLevelSecurity:
    """The database refuses too, whatever the code asks."""

    def seen_by(self, user, model):
        from modules.access.api import load_actor

        with rls.acting(load_actor(user).context()):
            return model.objects.count()

    @pytest.mark.parametrize("role", [role for role in Role if role != Role.OUTREACH_WORKER])
    def test_other_roles(self, world, phone, role):
        phone.send(phone.write(wants_bed=True))
        user = world.staff(role)
        # A manager sees who asked for a bed, and still not what the phone wrote.
        asked = int(role == Role.SHELTER_MANAGER)
        assert [self.seen_by(user, model) for model in (Contact, SyncAction)] == [asked, 0]
        desk = role in (Role.INTAKE_WORKER, Role.SHELTER_MANAGER)
        assert self.seen_by(user, BedAsk) == desk

    def test_an_outreach_worker_reads_no_guest_and_no_bed(self, world, phone):
        phone.send(phone.write(wants_bed=True))
        world.stay("Someone", world.bed("1-01"))
        for model in (Guest, WaitlistEntry, Allocation, BedAsk):
            assert self.seen_by(phone.user, model) == 0
        assert self.seen_by(phone.user, Contact) == 1

    def test_another_team_and_another_organisation(self, world, phone):
        phone.send(phone.write())
        north = Phone(world, team="Team North").user
        theirs = world.staff(Role.OUTREACH_WORKER, organisation=world.theirs)
        assert [self.seen_by(user, Contact) for user in (north, theirs)] == [0, 0]


def test_put_in_team(world, capsys):
    from django.core.management import CommandError, call_command

    worker, other = world.staff(Role.OUTREACH_WORKER), world.staff(Role.INTAKE_WORKER)
    call_command("put_in_team", worker.email, "Team East")
    [member] = rows(TeamMember)
    assert (member.staff_id, len(rows(Team, name="Team East"))) == (worker.pk, 1)
    with pytest.raises(CommandError):
        call_command("put_in_team", other.email, "Team East")
