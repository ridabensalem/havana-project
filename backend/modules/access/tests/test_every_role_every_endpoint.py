"""One table says who may use what. An endpoint that is missing here fails the build.

A later step adds its endpoints to TABLE. An endpoint without a policy fails too.
"""

import json

import pytest
from django.core.management import call_command
from django.urls import URLResolver, get_resolver

from modules.access.models import Role
from modules.access.tests.helpers import signed_in
from modules.core.policies import Policy

EVERYONE = set(Role) | {"visitor"}
ALL_STAFF = set(Role)

TABLE = {
    ("GET", "health"): EVERYONE,
    ("GET", "schema/"): EVERYONE,
    ("GET", "settings"): EVERYONE,
    ("POST", "demo/reset"): EVERYONE,
    ("POST", "demo/login"): EVERYONE,
    ("GET", "me"): ALL_STAFF,
    ("PUT", "session"): ALL_STAFF,
    ("GET", "audit-events"): {Role.AUDITOR},
}
BODIES = {
    ("POST", "demo/login"): {"persona": "dana"},
    ("PUT", "session"): {"shared_computer": True},
}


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
    response = client.generic(
        method,
        f"/api/v1/{route}",
        data=json.dumps(BODIES.get((method, route), {})),
        content_type="application/json",
    )
    if who in TABLE[method, route]:
        assert response.status_code in (200, 204), response.content
    else:
        assert response.status_code == (401 if who == "visitor" else 403), response.content


@pytest.mark.parametrize(("method", "route"), [k for k, v in TABLE.items() if "visitor" not in v])
class TestWhoIsStoppedEverywhere:
    def ask(self, client, method, route):
        return client.generic(method, f"/api/v1/{route}", content_type="application/json")

    def test_someone_who_only_gave_a_password(self, world, method, route):
        client = signed_in(world.staff(Role.AUDITOR), two_steps=False)
        response = self.ask(client, method, route)
        assert (response.status_code, response.json()["code"]) == (403, "two_steps_needed")

    def test_someone_without_a_role(self, world, method, route):
        response = self.ask(signed_in(world.staff()), method, route)
        assert (response.status_code, response.json()["code"]) == (403, "no_role")
