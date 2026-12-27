"""Phase 4: one cold night across three shelters, through the requests that the pages send.

Two open shelters and a protected one. Two teams outside. The test keeps its own book of
everyone, and the page "Tonight" must say the same all night. Once there are beds for all,
and once there are not. Then the page has to say so.
"""

import json
import random
from datetime import timedelta

import pytest
from django.core.management import call_command

from modules.access.models import Role, Site, StaffUser
from modules.core import clock, messages, rls
from modules.outreach.models import Alert, ColdPlan
from testing import send, signed_in
from tests.cold import Outside, look, put_in_team, readings

CURVE = [-3, -4, -5, -5.4, -5.8, -6.2, -6.5, -6.8, -7, -6.8, -6.5, -6.1, -5.6, -4.8, -3.4, -1.8]


class Network:
    def __init__(self, world, night, beds):
        self.world, self.time, self.chance = world, night, random.Random(15)  # noqa: S311
        night.at(16)
        self.staff = 0
        self.admin = signed_in(self.user(Role.ORGANISATION_ADMIN))
        with rls.system():
            # The three shelters of this test are the only ones.
            Site.objects.filter(organisation=world.ours).update(closed_at=clock.now())
        self.desks, self.managers, self.cooks = {}, {}, {}
        for name, protected in (("North", False), ("South", False), ("Quiet", True)):
            body = {"name": name, "protected": protected, "timezone": None, "minutes_by_van": 9}
            slug = self.do(self.admin, "POST", "shelters", body)["slug"]
            room = {"name": "Room 1", "kind": "men", "beds": beds}
            self.do(self.admin, "POST", f"shelters/{slug}/rooms", room)
            self.desks[slug] = self.hire(slug, "intake_worker")
            self.managers[slug] = self.hire(slug, "shelter_manager")
            self.cooks[slug] = self.hire(slug, "kitchen_lead")
        self.open = list(self.desks)[:2]
        self.quiet = list(self.desks)[2]
        call_command("extra_space", self.open[0], "Hall", "3")
        self.teams, self.phones = [], []
        for name in ("Team One", "Team Two"):
            user = self.user(Role.OUTREACH_WORKER)
            self.teams.append(put_in_team(user, world.ours, name))
            self.phones.append(Outside(user))

        self.book = {}  # name: "waits", "bed", "ride" or "gone"
        self.contacts = {}

    def user(self, role):
        self.staff += 1
        return self.world.staff(role)

    def hire(self, slug, role):
        self.staff += 1
        person = {"role": role, "site": slug, "until": None, "name": f"New {role}"}
        person["email"] = f"{role}.{slug}@example.org"
        made = self.do(self.admin, "POST", "people", person)
        StaffUser.objects.filter(pk=made["id"]).update(first_password_until=None)
        return signed_in(StaffUser.objects.get(pk=made["id"]))

    def do(self, client, method, path, body=None):
        answer = send(client, method, path, body)
        assert answer.status_code in (200, 201, 204), (path, answer.content)
        return answer.json() if answer.content else None

    def tonight(self, slug=None):
        manager = self.managers[slug or self.open[0]]
        return self.do(manager, "GET", "cold-plans/tonight")

    def board(self, slug):
        return self.do(self.desks[slug], "GET", f"sites/{slug}/board")

    def free(self, slug):
        rooms = self.board(slug)["rooms"]
        return [bed["id"] for room in rooms for bed in room["beds"] if bed["status"] == "free"]

    def ask(self, name):
        phone = self.chance.choice(self.phones)
        self.contacts[name] = phone.meets(name)
        self.book[name] = "waits"

    def give_bed(self, slug, name):
        """The desk finds them on its own list, holds a bed, and they lie down."""
        who = next(
            row["who"]["id"] for row in self.board(slug)["waiting"] if row["who"]["name"] == name
        )
        body = {"bed": self.free(slug)[0], "guest": who}
        hold = self.do(self.desks[slug], "POST", "bed-holds", body)["id"]
        self.do(self.desks[slug], "POST", "stays", {"hold": hold})
        self.book[name] = "bed"

    def refuse(self, name):
        for slug in self.open:
            asks = self.do(self.desks[slug], "GET", "outreach/requests")["requests"]
            number = next(row["id"] for row in asks if row["name"] == name)
            self.do(self.desks[slug], "POST", f"outreach/requests/{number}/no-bed")
        self.book[name] = "gone"

    def drive(self, team, slug, names):
        here = clock.now() + timedelta(minutes=30)
        body = {
            "people": [self.contacts[name] for name in names],
            "to": slug,
            "arrives": f"{here:%H:%M}",
        }
        manager = self.managers[self.open[0]]
        self.do(manager, "POST", f"cold-plans/rides/{self.teams[team].pk}", body)
        for name in names:
            self.book[name] = "ride"

    def check(self):
        """Every manager reads the same numbers, and they are the ones in the book."""
        states = list(self.book.values())
        expected = {
            "asked": len(states),
            "have_bed": states.count("bed"),
            "on_the_way": states.count("ride"),
            "turned_away": states.count("gone"),
            "waiting": states.count("waits"),
        }
        for slug in self.managers:
            found = self.tonight(slug)["promise"]
            assert {key: found[key] for key in expected} == expected
            assert {person["name"] for person in found["gone"]} == {
                name for name, state in self.book.items() if state == "gone"
            }


@pytest.fixture
def forecast(moving):
    """Each time it is asked, it says something a little different."""
    chance = random.Random(4)  # noqa: S311
    later = [2] * 24

    def shaky(_):
        curve = [-1, -2, *CURVE, *later]
        return readings(*[degrees + chance.uniform(-0.4, 0.4) for degrees in curve])

    moving.readings = shaky
    return moving


@pytest.mark.parametrize("beds", [6, 3], ids=["beds for all", "too few beds"])
def test_simulated_cold_night(world, forecast, settings, beds, django_capture_on_commit_callbacks):
    net = Network(world, forecast, beds)
    enough = beds == 6

    def pass_time(hour, minute=0):
        forecast.at(hour, minute)
        with django_capture_on_commit_callbacks(execute=True):
            look(world)

    # The forecast opens the plan, and everyone on duty hears it once.
    pass_time(16)
    assert net.tonight()["plan"]["opened_by"] is None
    # Three at each shelter, and the two teams.
    told = [to for to, kind in messages.service().sent if kind == "cold_plan_open"]
    assert len(told) == len(set(told)) == 11
    for cook in net.cooks.values():
        assert cook.get("/api/v1/cold-plans/tonight").status_code == 403

    # Nine people ask between six and eight. One bed at a time.
    first, second = net.open
    names = [f"Person {letter}" for letter in "ABCDEFGHI"]
    for place, name in enumerate(names):
        pass_time(18 + place // 4, place % 4 * 15)
        net.ask(name)
        net.check()
    pass_time(20, 30)
    for name in names[:2]:
        net.give_bed(first, name)
        net.check()
    net.drive(0, second, names[2:4])
    net.check()
    # They arrive.
    pass_time(21)
    for name in names[2:4]:
        net.give_bed(second, name)
        net.check()

    # The regular beds of the first shelter fill up. The manager opens the hall.
    pass_time(21, 30)
    left = names[4:]
    while left and net.free(first):
        net.give_bed(first, left.pop(0))
        net.check()
    extra = f"cold-plans/extra-beds/{first}"
    net.do(net.managers[first], "PUT", extra, {"ready": 1})
    net.do(net.managers[first], "POST", f"{extra}/show")
    if left:
        net.give_bed(first, left.pop(0))
        net.check()
    while left and net.free(second):
        net.give_bed(second, left.pop(0))
        net.check()

    pass_time(23)
    assert bool(left) != enough
    if left:
        # Every shelter says no to one. The others wait, and the page says that too.
        net.refuse(left[0])
        net.check()
        assert net.tonight()["promise"]["turned_away"] == 1
    # A protected shelter has beds, and is never a place to drive to.
    ride = net.do(net.managers[first], "GET", f"cold-plans/rides/{net.teams[0].pk}")
    assert [site["slug"] for site in ride["shelters"]] == net.open

    # The night goes on with a shaky forecast.
    for hour in (0, 1, 2, 3, 4, 5, 6, 7, 8):
        pass_time(hour)
        pass_time(hour, 30)
        net.check()
    assert net.tonight()["plan"]["is_open"]

    # In the morning the plan closes once, and whoever still waited was turned away.
    for hour in (9, 10, 11):
        pass_time(hour)
        pass_time(hour, 30)
    found = net.tonight()
    assert found["plan"]["is_open"] is False
    gone = sum(state in ("gone", "waits") for state in net.book.values())
    assert (gone == 0) == enough
    assert found["promise"]["asked"] == len(names)
    assert found["promise"]["turned_away"] == gone
    assert found["promise"]["have_bed"] == len(names) - gone
    with rls.system():
        assert ColdPlan.objects.count() == 1
        assert Alert.objects.count() == 2 * 11
    sent = messages.service().sent
    assert len(sent) == len(set(sent)) == 22

    # Whoever sleeps in the hall stays, but nobody new gets a bed there.
    hall = [room for room in net.board(first)["rooms"] if room["kind"] == "extra"]
    assert all(bed["status"] == "occupied" for room in hall for bed in room["beds"])
    # The kitchen cooked for them without a name.
    for slug, cook in net.cooks.items():
        text = json.dumps(net.do(cook, "GET", f"sites/{slug}/kitchen"))
        assert not any(name in text for name in names)
