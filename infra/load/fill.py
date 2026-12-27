"""Fills an empty system for the load test: 20 shelters, 1,000 beds, 50,000 guests, 200 staff.

Everything is invented. Never run it on a system that somebody uses: load-test.sh starts one of
its own. It prints the sessions of the 200 people, so that the test does not sign in 200 times.
"""

import json
import sys
from datetime import date, datetime, timedelta
from importlib import import_module
from random import Random
from uuid import uuid4

from django.conf import settings
from django.contrib.auth import BACKEND_SESSION_KEY, HASH_SESSION_KEY, SESSION_KEY, get_user_model
from django.db.backends.postgresql.psycopg_any import DateTimeTZRange

from modules.access.models import Organisation, Role, RoleAssignment, Site
from modules.access.sessions import TWO_STEPS_DONE
from modules.beds.models import Allocation, Bed, Room, WaitlistEntry
from modules.cases.models import Case, Goal, Note, NoteVersion, Task, TeamMember
from modules.core import clock, rls
from modules.guests.duplicates import KEYS_VERSION, keys
from modules.guests.models import Guest
from modules.kitchen.models import Batch, Item, MealPlan, StockMovement

SITES, BEDS, GUESTS, STAFF = 20, 50, 50_000, 10
ROLES = [Role.INTAKE_WORKER] * 6 + [Role.CASE_WORKER] * 2 + [Role.SHELTER_MANAGER, Role.KITCHEN_LEAD]
KINDS = ["men"] * 5 + ["women"] * 3 + ["family", "step_free"]

random = Random(20)
now = clock.now()
today = now.date()
if get_user_model().objects.exists():
    sys.exit("This system is not empty.")


def word() -> str:
    parts = [random.choice("bdfgklmnprstvz") + random.choice("aeiou") for _ in range(random.randint(2, 4))]
    return "".join(parts).capitalize()


def store(rows, size=2_000):
    return type(rows[0]).objects.bulk_create(rows, batch_size=size)


with rls.system():
    ours = Organisation.objects.create(slug="load", name="Load test")
    sites = store([Site(organisation=ours, slug=f"site-{n}", name=f"Site {n}") for n in range(SITES)])
    users, held = [], []
    for site in sites:
        for place, role in enumerate(ROLES):
            user = get_user_model()(email=f"{site.slug}-{place}@example.org", name=word())
            user.set_unusable_password()
            users.append(user)
            held.append(
                RoleAssignment(
                    staff=user, role=role, organisation=ours, site=site,
                    starts_at=now - timedelta(days=100),
                )
            )
    store(users)
    store(held)

    rooms = store([Room(site=site, name=f"Room {n}", kind=kind) for site in sites for n, kind in enumerate(KINDS)])
    beds = store([Bed(room=room, label=f"{room.name[5:]}-{n:02}") for room in rooms for n in range(BEDS // len(KINDS))])

    guests = []
    for _ in range(GUESTS):
        name = word()
        guests.append(
            Guest(
                organisation=ours, nickname=name, birth_year=random.randint(1940, 2006),
                needs=["step_free"] if random.random() < 0.08 else [],
                name_keys=keys([name, ""]), name_keys_version=KEYS_VERSION,
            )
        )
    store(guests)

    # Every bed for 90 nights: someone stays some nights, then it is empty for one now and then.
    stays, waited, free = [], [], iter(guests)
    site_of = {room.pk: room.site for room in rooms}
    evening = datetime.combine(today, now.timetz().replace(hour=18, minute=0, second=0, microsecond=0))
    for bed in beds:
        day = evening - timedelta(days=90 + random.randint(0, 5))
        while day < evening:
            until = day + timedelta(days=random.randint(1, 20), hours=-8)
            guest = next(free)
            stays.append(
                Allocation(
                    bed=bed, guest=guest, kind="stay",
                    period=DateTimeTZRange(day, until if until < now else None),
                )
            )
            waited.append(
                WaitlistEntry(
                    site=site_of[bed.room_id], guest=guest, fits=["men"], source="at_door",
                    since=day - timedelta(minutes=random.randint(5, 90)), closed_at=day,
                )
            )
            day = until + timedelta(hours=8, days=random.random() < 0.3)
            if until >= now:
                break
    store(stays)
    # The 10% of beds that are free now, and 12 people on each list.
    inside = [stay for stay in stays if stay.period.upper is None]
    for stay in random.sample(inside, len(inside) // 10):
        stay.period = DateTimeTZRange(stay.period.lower, now - timedelta(hours=1))
        if stay.period.lower < stay.period.upper:
            stay.save(update_fields=["period"])
    waited += [
        WaitlistEntry(
            site=site, guest=next(free), fits=["men", "women"], source="at_door",
            since=now - timedelta(minutes=random.randint(5, 300)),
        )
        for site in sites for _ in range(12)
    ]
    store(waited)

    cases, team, goals, tasks, notes, versions = [], [], [], [], [], []
    workers = {site.pk: [r.staff for r in held if r.site == site and r.role == Role.CASE_WORKER] for site in sites}
    for stay in inside:
        site = site_of[stay.bed.room_id]
        case = Case(organisation=ours, site=site, guest=stay.guest, started_at=now - timedelta(days=20))
        cases.append(case)
        worker = random.choice(workers[site.pk])
        team.append(TeamMember(case=case, staff=worker, joined_at=case.started_at))
        for area in ("housing", "income", "health"):
            goal = Goal(case=case, area=area, text="An invented goal")
            goals.append(goal)
            tasks += [
                Task(case=case, goal=goal, text="An invented step", due=today + timedelta(days=n * 3), place=n)
                for n in range(3)
            ]
        for _ in range(4):
            note = Note(case=case, author=worker, written_at=now - timedelta(days=3))
            notes.append(note)
            versions.append(NoteVersion(case=case, note=note, number=1, text="Invented.", saved_at=note.written_at))
    for rows in (cases, team, goals, tasks, notes, versions):
        store(rows)

    items, batches, moves = [], [], []
    leads = {r.site_id: r.staff for r in held if r.role == Role.KITCHEN_LEAD}
    for site in sites:
        for n in range(15):
            item = Item(site=site, name=f"Item {n}", unit="kg", daily_use=5)
            items.append(item)
            for b in range(4):
                batch = Batch(site=site, item=item, code=f"B-{n}-{b}", use_by=date.today() + timedelta(days=5 + b))  # noqa: DTZ011
                batches.append(batch)
                moves += [
                    StockMovement(
                        site=site, batch=batch, kind=kind, amount=amount,
                        at=now - timedelta(days=d), staff=leads[site.pk],
                    )
                    for d, (kind, amount) in enumerate([("used", -5)] * 9 + [("delivery", 60)])
                ]
    store(items)
    store(batches)
    store(moves)
    store([MealPlan(site=site, date=today + timedelta(days=d)) for site in sites for d in range(7)])

    people = []
    Store = import_module(settings.SESSION_ENGINE).SessionStore
    stamp = clock.real_now().timestamp()
    for assignment in held:
        user, session = assignment.staff, Store()
        session.update({
            SESSION_KEY: str(user.pk), HASH_SESSION_KEY: user.get_session_auth_hash(),
            BACKEND_SESSION_KEY: settings.AUTHENTICATION_BACKENDS[0], TWO_STEPS_DONE: str(user.pk),
            "started_at": stamp, "active_at": stamp, "shared_computer": True,
        })
        session.save()
        people.append({"session": session.session_key, "role": assignment.role, "site": assignment.site.slug})

numbers = {
    "sites": len(sites), "beds": len(beds), "guests": len(guests), "stays": len(stays),
    "cases": len(cases), "stock lines": len(moves), "staff": len(users), "id": str(uuid4()),
}
print("FILLED " + json.dumps({"numbers": numbers, "people": people}))
