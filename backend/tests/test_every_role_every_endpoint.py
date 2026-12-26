"""One table says who may use what. An endpoint that is missing here fails the build.

A later step adds its endpoints to TABLE. An endpoint without a policy fails too.
"""

import re
from uuid import uuid4

import pytest
from django.core.management import call_command
from django.urls import URLResolver, get_resolver

from modules.access.models import Role
from modules.core.policies import Policy
from testing import send, signed_in

EVERYONE = set(Role) | {"visitor"}
ALL_STAFF = set(Role)
BED_STAFF = {Role.INTAKE_WORKER, Role.SHELTER_MANAGER}
INTAKE = {Role.INTAKE_WORKER}

TABLE = {
    ("GET", "health"): EVERYONE,
    ("GET", "schema/"): EVERYONE,
    ("GET", "settings"): EVERYONE,
    ("POST", "demo/reset"): EVERYONE,
    ("POST", "demo/login"): EVERYONE,
    ("GET", "me"): ALL_STAFF,
    ("PUT", "session"): ALL_STAFF,
    ("GET", "audit-events"): {Role.AUDITOR},
    ("GET", "sites/<slug:slug>/board"): BED_STAFF,
    ("GET", "sites/<slug:slug>/arrivals"): BED_STAFF,
    ("GET", "sites/<slug:slug>/bed-suggestions/<uuid:who_id>"): BED_STAFF,
    ("PATCH", "arrivals/<uuid:who_id>/steps"): BED_STAFF,
    ("GET", "live"): BED_STAFF,
    ("GET", "cold-plans/current"): BED_STAFF | {Role.OUTREACH_WORKER},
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
}


def example(world, method, route):
    """A real address and body, so that a role that is allowed gets a real answer."""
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
def test_role_against_endpoint(world, client, settings, method, route, who):
    settings.DEMO_MODE = True
    if route.startswith("demo/"):
        call_command("seed_demo")
    if who != "visitor":
        client = signed_in(world.staff(who))
    address, body = example(world, method, route)
    response = send(client, method, address, body)
    if who in TABLE[method, route]:
        assert response.status_code in (200, 201, 204), response.content
    else:
        assert response.status_code == (401 if who == "visitor" else 403), response.content


@pytest.mark.parametrize(("method", "route"), [k for k, v in TABLE.items() if "visitor" not in v])
class TestWhoIsStoppedEverywhere:
    def ask(self, client, method, route):
        address = re.sub(r"<uuid:\w+>", str(uuid4()), route).replace("<slug:slug>", "here")
        return send(client, method, address)

    def test_someone_who_only_gave_a_password(self, world, method, route):
        client = signed_in(world.staff(Role.AUDITOR), two_steps=False)
        response = self.ask(client, method, route)
        assert (response.status_code, response.json()["code"]) == (403, "two_steps_needed")

    def test_someone_without_a_role(self, world, method, route):
        response = self.ask(signed_in(world.staff()), method, route)
        assert (response.status_code, response.json()["code"]) == (403, "no_role")
