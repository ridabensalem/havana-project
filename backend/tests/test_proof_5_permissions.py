"""Hard problem 5: staff see only what they should. This half asks the API.

test_proof_5_permissions_database.py asks the database directly, without the API.

One table says who may use what. An endpoint that is missing here fails the build.

A later step adds its endpoints to TABLE. An endpoint without a policy fails too.
"""

import re
from datetime import timedelta
from uuid import uuid4

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client
from django.urls import URLResolver, get_resolver

from modules.access.models import PhoneNotice, Role, RoleAssignment
from modules.beds.models import ExtraSpace
from modules.core import clock, rls
from modules.core.policies import Policy
from modules.donations.models import Receipt
from modules.outreach.models import BedAsk, ColdPlan, Contact, Team
from testing import send, signed_in

EVERYONE = set(Role) | {"visitor"}
ALL_STAFF = set(Role)
BED_STAFF = {Role.INTAKE_WORKER, Role.SHELTER_MANAGER}
INTAKE = {Role.INTAKE_WORKER}
CASES = {Role.CASE_WORKER}
MANAGER = {Role.SHELTER_MANAGER}
OUTREACH = {Role.OUTREACH_WORKER}
ADMIN = {Role.ORGANISATION_ADMIN}
KITCHEN = {Role.KITCHEN_LEAD, Role.SHELTER_MANAGER}

TABLE = {
    ("GET", "health"): EVERYONE,
    ("GET", "schema/"): EVERYONE,
    ("GET", "settings"): EVERYONE,
    ("POST", "demo/reset"): EVERYONE,
    ("POST", "demo/login"): EVERYONE,
    ("GET", "me"): ALL_STAFF,
    ("PUT", "session"): ALL_STAFF,
    ("GET", "audit-events"): {Role.AUDITOR},
    ("GET", "audit-filters"): {Role.AUDITOR},
    ("GET", "people"): ADMIN,
    ("POST", "people"): ADMIN,
    ("GET", "people/<uuid:staff_id>"): ADMIN,
    ("POST", "people/<uuid:staff_id>/roles"): ADMIN,
    ("POST", "people/<uuid:staff_id>/remove-phone"): ADMIN,
    ("POST", "people/<uuid:staff_id>/end"): ADMIN,
    ("POST", "roles/<uuid:role_id>/end"): ADMIN,
    ("GET", "phone-notices"): MANAGER,
    ("POST", "phone-notices/<uuid:notice_id>/seen"): MANAGER,
    ("GET", "shelters"): ADMIN,
    ("POST", "shelters"): ADMIN,
    ("GET", "shelters/<slug:slug>"): ADMIN,
    ("POST", "shelters/<slug:slug>/rooms"): ADMIN,
    ("POST", "rooms/<uuid:room_id>/beds"): ADMIN,
    ("POST", "beds/<uuid:bed_id>/close"): ADMIN,
    ("POST", "beds/<uuid:bed_id>/open"): ADMIN,
    ("GET", "keeping"): ADMIN,
    ("PUT", "keeping"): ADMIN,
    ("POST", "sites/<slug:slug>/guest-data"): MANAGER,
    ("POST", "sites/<slug:slug>/guest-data/<uuid:who_id>/copy"): MANAGER,
    ("POST", "sites/<slug:slug>/guest-data/<uuid:who_id>/delete"): MANAGER,
    ("GET", "reports"): MANAGER | ADMIN | {Role.AUDITOR},
    ("GET", "reports/next-nights"): MANAGER,
    ("GET", "sites/<slug:slug>/board"): BED_STAFF,
    ("GET", "sites/<slug:slug>/arrivals"): BED_STAFF,
    ("GET", "sites/<slug:slug>/bed-suggestions/<uuid:who_id>"): BED_STAFF,
    ("PATCH", "arrivals/<uuid:who_id>/steps"): BED_STAFF,
    ("PUT", "arrivals/<uuid:who_id>/food-needs"): BED_STAFF,
    ("GET", "live"): BED_STAFF,
    ("GET", "cold-plans/current"): BED_STAFF | {Role.OUTREACH_WORKER},
    ("GET", "cold-plans/tonight"): MANAGER,
    ("POST", "cold-plans"): MANAGER,
    ("POST", "cold-plans/<uuid:plan_id>/override"): MANAGER,
    ("GET", "cold-plans/rides/<uuid:team_id>"): MANAGER,
    ("POST", "cold-plans/rides/<uuid:team_id>"): MANAGER,
    ("GET", "cold-plans/extra-beds/<slug:slug>"): MANAGER,
    ("PUT", "cold-plans/extra-beds/<slug:slug>"): MANAGER,
    ("DELETE", "cold-plans/extra-beds/<slug:slug>"): MANAGER,
    ("POST", "cold-plans/extra-beds/<slug:slug>/show"): MANAGER,
    ("GET", "outreach/tonight"): OUTREACH,
    ("POST", "sync/actions"): OUTREACH,
    ("GET", "outreach/requests"): BED_STAFF,
    ("POST", "outreach/requests/<uuid:ask_id>/no-bed"): BED_STAFF,
    ("GET", "consent-options"): INTAKE,
    ("POST", "guests"): INTAKE,
    ("POST", "guests/duplicate-check"): INTAKE,
    ("POST", "bed-suggestions"): INTAKE,
    ("DELETE", "merges/<uuid:merge_id>"): BED_STAFF,
    ("POST", "bed-holds"): BED_STAFF,
    ("DELETE", "bed-holds/<uuid:allocation_id>"): BED_STAFF,
    ("POST", "bed-holds/<uuid:allocation_id>/move"): BED_STAFF,
    ("POST", "beds/<uuid:bed_id>/ready"): BED_STAFF,
    ("POST", "stays"): BED_STAFF,
    ("POST", "stays/<uuid:allocation_id>/move"): BED_STAFF,
    ("POST", "stays/<uuid:allocation_id>/check-out"): BED_STAFF,
    ("GET", "cases"): CASES,
    ("POST", "cases"): CASES,
    ("GET", "cases/start/<uuid:guest_id>"): CASES,
    ("GET", "cases/<str:case_ref>"): CASES,
    ("PUT", "cases/<str:case_ref>"): CASES,
    ("POST", "cases/<str:case_ref>/team"): CASES,
    ("DELETE", "cases/<str:case_ref>/team/<uuid:staff_id>"): CASES,
    ("POST", "cases/<str:case_ref>/notes"): CASES,
    ("GET", "cases/<str:case_ref>/referrals"): CASES,
    ("POST", "cases/<str:case_ref>/referrals"): CASES,
    ("GET", "cases/<str:case_ref>/papers"): CASES,
    ("POST", "cases/<str:case_ref>/papers"): CASES,
    ("POST", "cases/<str:case_ref>/close-access"): CASES,
    ("PATCH", "tasks/<uuid:task_id>"): CASES,
    ("GET", "notes/<uuid:note_id>"): CASES,
    ("PUT", "notes/<uuid:note_id>"): CASES,
    ("GET", "referrals/<uuid:referral_id>"): CASES,
    ("PATCH", "referrals/<uuid:referral_id>"): CASES,
    ("GET", "papers/<uuid:paper_id>"): CASES,
    ("DELETE", "papers/<uuid:paper_id>"): CASES,
    ("GET", "reminders"): CASES,
    ("GET", "homes"): CASES,
    ("POST", "homes"): CASES,
    ("GET", "homes/<str:home_ref>"): CASES,
    ("PUT", "homes/<str:home_ref>"): CASES,
    ("POST", "homes/<str:home_ref>/applications"): CASES,
    ("POST", "applications/<uuid:application_id>/sent"): CASES,
    ("POST", "applications/<uuid:application_id>/answer"): CASES,
    ("POST", "applications/<uuid:application_id>/stop"): CASES,
    ("POST", "applications/<uuid:application_id>/tenancy"): CASES,
    ("GET", "tenancies/<uuid:tenancy_id>"): CASES,
    ("PUT", "tenancies/<uuid:tenancy_id>/rent-help"): CASES,
    ("POST", "follow-ups/<uuid:follow_up_id>"): CASES,
    ("POST", "emergency-access"): CASES,
    ("GET", "case-notices"): CASES | {Role.SHELTER_MANAGER},
    ("POST", "case-notices/<uuid:access_id>/seen"): CASES | {Role.SHELTER_MANAGER},
    ("GET", "sites/<slug:slug>/kitchen"): KITCHEN,
    ("PATCH", "sites/<slug:slug>/meal-plans/<date:day>"): KITCHEN,
    ("GET", "sites/<slug:slug>/deliveries"): KITCHEN,
    ("POST", "sites/<slug:slug>/deliveries"): KITCHEN,
    ("POST", "deliveries/<uuid:delivery_id>/take-back"): KITCHEN,
    ("POST", "sites/<slug:slug>/stock-counts"): KITCHEN,
    ("GET", "public/needs"): EVERYONE,
    ("POST", "public/pledges"): EVERYONE,
    ("POST", "public/gifts"): EVERYONE,
    ("GET", "donations"): MANAGER,
    ("POST", "donations/purchases"): MANAGER,
    ("POST", "donations/goods"): MANAGER,
    ("GET", "public/receipts/<str:number>"): EVERYONE,
    ("GET", "public/shifts"): EVERYONE,
    ("GET", "public/shifts/<slug:code>"): EVERYONE,
    ("POST", "public/signups"): EVERYONE,
    ("POST", "public/my-shifts"): EVERYONE,
    ("POST", "public/my-shifts/give-back"): EVERYONE,
    ("POST", "public/my-shifts/new-link"): EVERYONE,
    ("GET", "sites/<slug:slug>/shifts"): MANAGER,
    ("POST", "sites/<slug:slug>/shifts"): MANAGER,
    ("POST", "shifts/<uuid:shift_id>/cancel"): MANAGER,
    ("POST", "signups/<uuid:signup_id>/skill-seen"): MANAGER,
}
CASE_PARTS = ("cases", "tasks", "notes", "referrals", "papers", "emergency", "case-notices/")


def case_example(world, route, user):
    """A case with everything in it. The person who asks is in its team, if they may be."""
    helper = world.staff(Role.CASE_WORKER)
    client = signed_in(helper)
    guest = world.stay("Invented", world.bed("1-01"))
    if route in ("cases", "cases/start/<uuid:guest_id>"):
        return route.replace("<uuid:guest_id>", str(guest.pk)), {"guest": guest.pk}
    goals = [{"area": "papers", "text": "Card", "steps": [{"text": "Call"}]}]
    if user:
        client, helper = signed_in(user), user
    made = {"guest": guest.pk, "goals": goals}
    case = send(client, "POST", "cases", made).json()["id"]
    note = send(client, "POST", f"cases/{case}/notes", {"text": "One"}).json()["id"]
    refer = {"to": "Clinic", "area": "health", "text": "A cough", "agreed": True}
    referral = send(client, "POST", f"cases/{case}/referrals", refer).json()["id"]
    paper = upload(client, case).json()["id"]
    task = client.get(f"/api/v1/cases/{case}").json()["goals"][0]["steps"][0]["id"]
    colleague = world.staff(Role.CASE_WORKER)
    if "/team/" in route:
        send(client, "POST", f"cases/{case}/team", {"staff": colleague.pk})
    notice = ""
    if route.startswith("case-notices"):
        reason = {"who": "1-01", "reason": "An invented reason"}
        send(signed_in(colleague), "POST", "emergency-access", reason)
        notice = client.get("/api/v1/case-notices").json()["notices"][0]["id"]
    address = route
    for name, value in {
        "<str:case_ref>": case,
        "<uuid:staff_id>": colleague.pk,
        "<uuid:task_id>": task,
        "<uuid:note_id>": note,
        "<uuid:referral_id>": referral,
        "<uuid:paper_id>": paper,
        "<uuid:access_id>": notice,
    }.items():
        address = address.replace(name, str(value))
    bodies = {
        "team": {"staff": colleague.pk},
        "notes": {"text": "Two", "version": 1},
        "referrals": {**refer, "answer": "yes"},
        "tasks": {"done": True},
        "emergency-access": {"who": "1-01", "reason": "An invented reason"},
    }
    body = {"version": 1, "stage": "plan_made", "goals": goals}
    for part, content in bodies.items():
        if part in route:
            body = content
    return address, body


HOME_PARTS = ("homes", "applications", "tenancies", "follow-ups")


def home_example(world, route, user):
    """A home, as far as this route needs it: a visit, a yes from the landlord, someone in it."""
    client = signed_in(user or world.staff(Role.CASE_WORKER))
    day = clock.now().date()
    form = {
        "address": "Invented Lane 1", "people": 1, "floor": 0, "step_free": True, "heating": True,
        "rent_cents": 50_000, "free_from": day, "landlord": "Invented Homes",
    }  # fmt: skip
    home = send(client, "POST", "homes", form).json()["id"]
    if route.startswith("homes") and "applications" not in route:
        return route.replace("<str:home_ref>", home), form
    guest = world.stay("Invented", world.bed("1-01"))
    case = send(client, "POST", "cases", {"guest": guest.pk, "goals": []}).json()["id"]
    visit = {"case": case, "day": day, "step": "Visit"}
    if route.startswith("homes"):
        return route.replace("<str:home_ref>", home), visit
    ref = send(client, "POST", f"homes/{home}/applications", visit).json()["id"]
    address = route.replace("<uuid:application_id>", ref)
    if route.endswith(("sent", "stop")):
        return address, {}
    send(client, "POST", f"applications/{ref}/sent")
    if route.endswith("answer"):
        return address, {"yes": True}
    send(client, "POST", f"applications/{ref}/answer", {"yes": True})
    until = day + timedelta(days=90)
    move = {
        "starts_on": day, "rent_cents": 50_000, "help_cents": 10_000, "help_until": until,
        "bedding": False, "cooking": False, "contact": False,
    }  # fmt: skip
    if route.endswith("tenancy"):
        return address, move
    lives = send(client, "POST", f"applications/{ref}/tenancy", move).json()["id"]
    visits = client.get(f"/api/v1/tenancies/{lives}").json()["visits"]
    address = route.replace("<uuid:tenancy_id>", lives)
    body = {"cents": 5_000, "until": until, "result": "home"}
    return address.replace("<uuid:follow_up_id>", visits[0]["id"]), body


def upload(client, case):
    file = SimpleUploadedFile("invented.png", b"\x89PNG\r\n\x1a\nInvented")
    return client.post(
        f"/api/v1/cases/{case}/papers",
        {"kind": "passport", "agreed": "true", "file": file},
        headers={"idempotency-key": str(uuid4())},
    )


def kitchen_example(world, method, route, *, ask=False):
    """With `ask`, only what to send. Otherwise there is a delivery first."""
    today = clock.now().date()
    new = {"name": f"Item {uuid4()}", "unit": "kg", "daily_use": 2}
    delivery = {"new_item": new, "amount": 5, "code": "", "use_by": today, "came_from": "Bakery"}
    address = route.replace("<slug:slug>", "here").replace("<date:day>", str(today))
    if ask:
        return method, address, delivery
    helper = signed_in(world.staff(Role.KITCHEN_LEAD))
    made = send(helper, "POST", "sites/here/deliveries", delivery).json()
    address = address.replace("<uuid:delivery_id>", made["id"])
    if "stock-counts" in route:
        count = {"batch": made["batch"], "expected": 5, "counted": 5}
        return address, {"counts": [count]}
    if "meal-plans" in route:
        return address, {"spare": 2}
    another = {**new, "name": f"Item {uuid4()}"}
    return address, {**delivery, "new_item": another}


def public_example(route):
    """The demo evening has a shift, a need and a receipt."""
    code = "cook-for-the-shared-table-27-dec"
    signup = {"shift": code, "name": "New", "email": "new@example.org", "has_skill": True}
    if route.startswith("public/my-shifts"):
        if route.endswith("new-link"):
            return route, {"email": "new@example.org"}
        link = send(Client(), "POST", "public/signups", signup).json()["link"]
        return route, {"key": link.partition("#")[2], "shift": code}
    if route == "public/gifts":
        return route, {"cents": 1_000}
    address = route.replace("<slug:code>", code).replace("<str:number>", "HH-2048")
    return address, {"need": "blankets", "amount": 1} if "pledges" in route else signup


def shift_example(world, route):
    helper = signed_in(world.staff(Role.SHELTER_MANAGER))
    body = {"name": "Invented", "day": clock.now().date() + timedelta(days=2), "places": 2}
    body |= {"starts": "17:00", "until": "20:00", "skill": "driving", "on_arrival": ""}
    if route.startswith("sites"):
        return route.replace("<slug:slug>", "here"), body
    send(helper, "POST", "sites/here/shifts", body)
    code = Client().get("/api/v1/public/shifts").json()["shifts"][0]["code"]
    signup = {"shift": code, "name": "New", "email": "new@example.org", "has_skill": True}
    link = send(Client(), "POST", "public/signups", signup).json()["link"]
    send(Client(), "POST", "public/my-shifts", {"key": link.partition("#")[2]})
    row = helper.get("/api/v1/sites/here/shifts").json()["shifts"][0]
    address = route.replace("<uuid:shift_id>", row["id"])
    return address.replace("<uuid:signup_id>", row["people"][0]["id"]), {}


def admin_example(world, method, route):
    """Staff, shelters and keeping records."""
    helper = world.staff(Role.INTAKE_WORKER)
    bed = world.bed("1-01")
    with rls.system():
        room, role = bed.room_id, RoleAssignment.objects.get(staff=helper).pk
    address = route
    for name, value in {
        "<uuid:staff_id>": helper.pk,
        "<uuid:role_id>": role,
        "<uuid:room_id>": room,
        "<uuid:bed_id>": bed.pk,
        "<slug:slug>": "here",
    }.items():
        address = address.replace(name, str(value))
    job = {"role": "case_worker", "site": "here", "until": None}
    bodies = {
        "people": {**job, "name": "New", "email": "new@example.org"},
        "roles": job,
        "remove-phone": {"how": "I met them"},
        "shelters": {"name": "New", "protected": False, "timezone": None, "minutes_by_van": None},
        "rooms": {"name": "Room 9", "kind": "men", "beds": 2},
        "beds": {"label": "9-01"},
        "close": {"reason": "repair"},
        "keeping": {"guests": 24, "cases": 12, "never_stayed": 3},
    }
    return address, bodies.get(route.rpartition("/")[2], {})


def notice_example(world, route):
    helper = world.staff(Role.INTAKE_WORKER)
    admin = signed_in(world.staff(Role.ORGANISATION_ADMIN))
    send(admin, "POST", f"people/{helper.pk}/remove-phone", {"how": "I met them"})
    with rls.system():
        return route.replace("<uuid:notice_id>", str(PhoneNotice.objects.get().pk)), {}


def outreach_example(world, route, user):
    now = clock.now().isoformat()
    action = {"id": uuid4(), "contact": uuid4(), "kind": "contact", "number": 1, "at": now}
    action |= {"name": "Invented", "place": "Here", "wants_bed": True, "met_at": now}
    if route.endswith("no-bed"):
        worker = world.staff(Role.OUTREACH_WORKER)
        assert (
            send(
                signed_in(worker), "POST", "sync/actions", {"staff": worker.pk, "actions": [action]}
            ).status_code
            == 200
        )
        with rls.system():
            return route.replace("<uuid:ask_id>", str(BedAsk.objects.get().pk)), {}
    return route, {"staff": user.pk if user else uuid4(), "actions": [action]}


def cold_night_example(world, route):
    now = clock.now()
    body = {"reason": "An invented reason", "ready": 3, "to": "here", "arrives": f"{now:%H:%M}"}
    with rls.system():
        ours = world.ours.pk
        if route != "cold-plans":
            plan = ColdPlan.objects.create(organisation_id=ours, opened_at=now)
            route = route.replace("<uuid:plan_id>", str(plan.pk))
        team = Team.objects.create(organisation_id=ours, name="Team North")
        worker = world.staff(Role.OUTREACH_WORKER).pk
        contact = Contact.objects.create(
            id=uuid4(), organisation_id=ours, team=team, made_by=worker, changed_by=worker,
            name="Invented", place="Here", wants_bed=True, met_at=now, asked_at=now,
            changed_at=now, version=uuid4(),
        )  # fmt: skip
        ExtraSpace.objects.create(site=world.here, place="Hall", at_most=5, ready=2)
    world.bed("1-01")
    address = route.replace("<uuid:team_id>", str(team.pk)).replace("<slug:slug>", "here")
    return address, {**body, "people": [contact.pk]}


def example(world, method, route, user=None):
    """A real address and body, so that a role that is allowed gets a real answer."""
    if route.startswith(("outreach/", "sync/")):
        return outreach_example(world, route, user)
    if route.startswith("cold-plans") and not route.endswith("current"):
        return cold_night_example(world, route)
    if route.startswith("public/"):
        return public_example(route)
    if TABLE[method, route] == ADMIN:
        return admin_example(world, method, route)
    if route.startswith("phone-notices"):
        return notice_example(world, route)
    if "guest-data" in route:
        who = str(world.guest("Invented").pk)
        address = route.replace("<slug:slug>", "here").replace("<uuid:who_id>", who)
        return address, {"text": "Inv", "name": "Invented", "asked": True}
    if route.startswith("donations"):
        with rls.system():
            Receipt.objects.create(
                number=f"HH-{uuid4().hex[:8]}", organisation=world.ours, cents=1_000,
                given_on=clock.now().date(), made_at=clock.now(),
            )  # fmt: skip
        return route, {"what": "Milk", "cents": 100, "promise": "", "amount": 1}
    if TABLE[method, route] == MANAGER:
        return shift_example(world, route)
    if TABLE[method, route] == KITCHEN:
        return kitchen_example(world, method, route)
    if route.endswith("food-needs"):
        body = {"site": "here", "needs": ["no_nuts"], "agreed": True}
        return f"arrivals/{world.guest().pk}/food-needs", body
    if route.startswith(HOME_PARTS):
        return home_example(world, route, user)
    if route.startswith(CASE_PARTS):
        return case_example(world, route, user)
    if route == "demo/login":
        return route, {"persona": "dana"}
    if route == "session":
        return route, {"shared_computer": True}
    if route in ("guests", "guests/duplicate-check", "bed-suggestions"):
        return route, {"site": "here", "nickname": "Invented", "fits": ["men"]}
    if route.startswith("merges"):
        helper = signed_in(world.staff(Role.INTAKE_WORKER))
        body = {"site": "here", "nickname": "Invented", "same_as": world.guest().pk}
        return f"merges/{send(helper, 'POST', 'guests', body).json()['merge']}", {}
    if route.startswith("arrivals"):
        body = {"site": "here", "direction": "in", "step": "bed_shown", "done": True}
        return f"arrivals/{world.guest().pk}/steps", body
    if route == "live":
        return "live?site=here", {}
    if not route.startswith(("bed", "stays", "sites")):
        return route, {}
    bed, other = world.bed("1-01"), world.bed("1-02")
    guest = world.guest()
    if route == "bed-holds":
        return route, {"bed": bed.pk, "guest": guest.pk}
    helper = signed_in(world.staff(Role.INTAKE_WORKER))
    held = send(helper, "POST", "bed-holds", {"bed": bed.pk, "guest": guest.pk}).json()["id"]
    if route == "stays":
        return route, {"hold": held}
    if route.startswith("stays/"):
        send(helper, "POST", "stays", {"hold": held})
    address = (
        route.replace("<slug:slug>", "here")
        .replace("<uuid:allocation_id>", held)
        .replace("<uuid:bed_id>", str(bed.pk))
        .replace("<uuid:who_id>", str(guest.pk))
    )
    if route.endswith("check-out"):
        return address, {"destination": "not_said"}
    return address, {"bed": other.pk} if route.endswith("move") else {}


def endpoints(patterns, prefix=""):
    for pattern in patterns:
        route = prefix + str(pattern.pattern)
        if isinstance(pattern, URLResolver):
            yield from endpoints(pattern.url_patterns, route)
        else:
            yield route, pattern.callback


def api_views():
    for route, callback in endpoints(get_resolver().url_patterns):
        if route.startswith("api/v1/"):
            yield route.removeprefix("api/v1/"), callback.view_class, callback.view_initkwargs


def methods_of(view_class):
    names = ("get", "post", "put", "patch", "delete")
    return [name.upper() for name in names if hasattr(view_class, name)]


def test_table_lists_exactly_the_endpoints_that_exist():
    real = {(method, route) for route, view, _ in api_views() for method in methods_of(view)}
    assert real == set(TABLE)


def test_every_endpoint_declares_a_policy():
    without = [
        route
        for route, view, options in api_views()
        if not isinstance(options.get("policy", getattr(view, "policy", None)), Policy)
    ]
    assert without == []


@pytest.mark.parametrize("who", [*Role, "visitor"])
@pytest.mark.parametrize(("method", "route"), TABLE)
def test_proof_5_permissions(world, client, settings, method, route, who):
    settings.DEMO_MODE = True
    if route.startswith(("demo/", "public/")):
        call_command("seed_demo")
    user = None if who == "visitor" else world.staff(who)
    if user:
        client = signed_in(user)
    for_themselves = who == Role.CASE_WORKER or route.startswith("sync/")
    address, body = example(world, method, route, user if for_themselves else None)
    if route.endswith("/papers") and method == "POST":
        response = upload(client, address.split("/")[1])
    else:
        response = send(client, method, address, body)
    if who in TABLE[method, route]:
        assert response.status_code in (200, 201, 204), response.content
    else:
        assert response.status_code == (401 if who == "visitor" else 403), response.content


@pytest.mark.parametrize(("method", "route"), [k for k, v in TABLE.items() if "visitor" not in v])
class TestWhoIsStoppedEverywhere:
    def ask(self, client, method, route):
        address = re.sub(r"<uuid:\w+>", str(uuid4()), route)
        address = (
            address.replace("<date:day>", "2026-12-25")
            .replace("<slug:slug>", "here")
            .replace("<str:case_ref>", str(uuid4()))
        )
        return send(client, method, address)

    def test_someone_who_only_gave_a_password(self, world, method, route):
        client = signed_in(world.staff(Role.AUDITOR), two_steps=False)
        response = self.ask(client, method, route)
        assert (response.status_code, response.json()["code"]) == (403, "two_steps_needed")

    def test_someone_without_a_role(self, world, method, route):
        response = self.ask(signed_in(world.staff()), method, route)
        assert (response.status_code, response.json()["code"]) == (403, "no_role")
