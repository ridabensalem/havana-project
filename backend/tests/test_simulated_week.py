"""Phase 2 is closed when this passes.

One invented shelter opens and runs for a week through the same requests that the pages send.
The test keeps its own book of what happened, and the reports must say the same.
"""

import random
from datetime import UTC, datetime, timedelta
from statistics import median

import pytest

from modules.access.models import Role, StaffUser
from modules.core import clock, rls
from modules.records import keeping
from testing import send, signed_in

FIRST_DAY = datetime(2027, 2, 1, tzinfo=UTC)
WEEK = 7


class Shelter:
    """The staff of Maple House, and the book of the test."""

    def __init__(self, world, monkeypatch):
        self.chance = random.Random(11)  # noqa: S311 The same week each time.
        monkeypatch.setattr(clock, "now", lambda: self.time)
        self.time = FIRST_DAY + timedelta(hours=8)
        self.admin = signed_in(world.staff(Role.ORGANISATION_ADMIN))
        self.auditor = signed_in(world.staff(Role.AUDITOR))
        body = {"name": "Maple House", "protected": False, "timezone": None, "minutes_by_van": 5}
        self.site = self.do(self.admin, "POST", "shelters", body)["slug"]
        for number, kind in ((1, "men"), (2, "women"), (3, "family")):
            room = {"name": f"Room {number}", "kind": kind, "beds": 8}
            self.do(self.admin, "POST", f"shelters/{self.site}/rooms", room)
        self.manager = self.hire("shelter_manager")
        self.desk = self.hire("intake_worker")
        self.cook = self.hire("kitchen_lead")

        self.beds = {}  # label: guest
        self.stays = {}  # guest: stay
        self.nights = []
        self.dinners = []
        self.waits = []
        self.number = 0

    def do(self, client, method, path, body=None, *, status=(200, 201, 204)):
        answer = send(client, method, path, body)
        assert answer.status_code in status, (path, answer.content)
        return answer.json() if answer.content else None

    def hire(self, role):
        job = {"role": role, "site": self.site, "until": None}
        person = {**job, "name": f"New {role}", "email": f"{role}@example.org"}
        made = self.do(self.admin, "POST", "people", person)
        user = StaffUser.objects.get(pk=made["id"])
        StaffUser.objects.filter(pk=user.pk).update(first_password_until=None)
        return signed_in(StaffUser.objects.get(pk=user.pk))

    def at(self, day, hour, minute=0):
        self.time = FIRST_DAY + timedelta(days=day, hours=hour, minutes=minute)

    def board(self):
        """Bed by label, as the desk sees it."""
        rooms = self.do(self.desk, "GET", f"sites/{self.site}/board")["rooms"]
        return {bed["label"]: bed for room in rooms for bed in room["beds"]}

    def free(self):
        return [label for label, bed in self.board().items() if bed["status"] == "free"]

    def arrive(self, day, hour, *, wait):
        """Asks at the door, waits, gets a bed, and lies down in it."""
        self.number += 1
        self.at(day, hour)
        form = {"site": self.site, "nickname": f"Guest {self.number:03}", "fits": ["men"]}
        guest = self.do(self.desk, "POST", "guests", form)["guest"]
        self.at(day, hour, wait)
        label = self.chance.choice(self.free())
        bed = self.board()[label]["id"]
        hold = self.do(self.desk, "POST", "bed-holds", {"bed": bed, "guest": guest})["id"]
        self.at(day, hour, wait + 5)
        self.stays[guest] = self.do(self.desk, "POST", "stays", {"hold": hold})["id"]
        self.beds[label] = guest
        self.waits.append(wait + 5)
        return guest

    def leave(self, guest):
        out = {"destination": "not_said"}
        self.do(self.desk, "POST", f"stays/{self.stays.pop(guest)}/check-out", out)
        label = next(label for label, who in self.beds.items() if who == guest)
        del self.beds[label]
        self.do(self.desk, "POST", f"beds/{self.board()[label]['id']}/ready")

    def move(self, guest):
        old = next(label for label, who in self.beds.items() if who == guest)
        new = self.chance.choice(self.free())
        bed = {"bed": self.board()[new]["id"]}
        moved = self.do(self.desk, "POST", f"stays/{self.stays[guest]}/move", bed)
        self.stays[guest] = moved["id"]
        self.beds[new] = self.beds.pop(old)
        self.do(self.desk, "POST", f"beds/{self.board()[old]['id']}/ready")

    def change_mind(self, day, hour):
        """Someone gets a bed and goes away again. This must not count anywhere."""
        self.number += 1
        self.at(day, hour)
        form = {"site": self.site, "nickname": f"Guest {self.number:03}", "fits": ["men"]}
        guest = self.do(self.desk, "POST", "guests", form)["guest"]
        bed = self.board()[self.free()[0]]["id"]
        hold = self.do(self.desk, "POST", "bed-holds", {"bed": bed, "guest": guest})["id"]
        self.do(self.desk, "DELETE", f"bed-holds/{hold}")

    def night(self, day):
        spare = self.chance.randrange(2, 6)
        date = (FIRST_DAY + timedelta(days=day)).date()
        self.do(self.cook, "PATCH", f"sites/{self.site}/meal-plans/{date}", {"spare": spare})
        self.nights.append(len(self.beds))
        self.dinners.append(len(self.beds) + spare)

    def report(self, client, nights=WEEK):
        rows = self.do(client, "GET", f"reports?nights={nights}")["shelters"]
        return next(row for row in rows if row["slug"] == self.site)


@pytest.fixture
def week(world, monkeypatch):
    shelter = Shelter(world, monkeypatch)
    chance = shelter.chance
    for day in range(WEEK):
        shelter.at(day, 9)
        for guest in chance.sample(sorted(shelter.stays), k=min(len(shelter.stays), day % 4)):
            shelter.leave(guest)
        if day == 3:  # A broken bed closes for two days.
            broken = shelter.board()[shelter.free()[0]]["id"]
            shelter.do(shelter.admin, "POST", f"beds/{broken}/close", {"reason": "repair"})
        if day == 5:
            shelter.do(shelter.admin, "POST", f"beds/{broken}/open")
        for number in range(8 if day == 0 else chance.randrange(2, 5)):
            shelter.arrive(day, 10 + number, wait=chance.randrange(5, 50))
        shelter.change_mind(day, 20)
        shelter.at(day, 21)
        shelter.move(chance.choice(sorted(shelter.stays)))
        shelter.night(day)
        # Awake at two, asleep at three.
        shelter.at(day, 26)
    shelter.at(WEEK, 10)
    return shelter


def test_the_reports_say_what_happened(week):
    found = week.report(week.manager)
    assert [column["beds"] for column in found["columns"]] == week.nights
    assert [column["dinners"] for column in found["columns"]] == week.dinners
    assert found["columns"][0]["first"] == "2027-02-01"
    assert found["beds"] == 24
    assert found["percent"] == round(100 * sum(week.nights) / WEEK / 24)
    assert found["dinners"] == sum(week.dinners)
    assert found["wait"]["guests"] == len(week.waits)
    assert found["wait"]["minutes"] == round(median(week.waits))
    assert week.report(week.auditor) == week.report(week.admin) == found
    # The week was not an empty one.
    assert min(week.nights) >= 5
    assert len(set(week.nights)) > 2


def test_the_reports_stay_the_same_when_guests_are_deleted(week, world):
    before = {nights: week.report(week.manager, nights) for nights in (7, 30, 90)}
    gone = [guest for guest in week.beds.values()][:2]
    for guest in gone:
        week.leave(guest)
        found = week.do(week.manager, "POST", f"sites/{week.site}/guest-data", {"text": "Guest"})
        name = next((row["name"] for row in found["found"] if row["id"] == guest), None)
        if name is None:  # The list shows ten at most. The full name finds everyone.
            number = next(
                number
                for number in range(1, week.number + 1)
                for row in week.do(
                    week.manager,
                    "POST",
                    f"sites/{week.site}/guest-data",
                    {"text": f"Guest {number:03}"},
                )["found"]
                if row["id"] == guest
            )
            name = f"Guest {number:03}"
        body = {"name": name, "asked": True}
        week.do(week.manager, "POST", f"sites/{week.site}/guest-data/{guest}/delete", body)
    assert {nights: week.report(week.manager, nights) for nights in (7, 30, 90)} == before


def test_years_later_no_guest_is_left_and_the_auditor_still_sees_who_did_what(week, world):
    from modules.access.api import organisations
    from modules.guests.models import Guest

    for guest in list(week.stays):
        week.leave(guest)
    week.at(3 * 366, 3)
    with rls.system():
        assert Guest.objects.count() > 10
        sites = organisations()[str(world.ours.pk)]
    keeping.clean_up(str(world.ours.pk), sites)
    with rls.system():
        assert Guest.objects.count() == 0
    rows = week.do(week.auditor, "GET", "audit-events?action=checked_in&until=2027-02-01")
    assert len(rows["results"]) == 8
    assert all(row["guest"].startswith("G-") for row in rows["results"])
