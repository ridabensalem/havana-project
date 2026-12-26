from uuid import uuid4

import pytest
from django.core.management import call_command

from modules.access.models import Role, RoleAssignment, Site, StaffUser
from modules.access.services import create_staff
from modules.core import rls

LOGIN = "/api/v1/demo/login"
PERSONAS = {
    "dana": ("Dana K.", "intake_worker", "/staff/beds"),
    "amira": ("Amira S.", "case_worker", "/staff/cases/rosa"),
    "tomas": ("Tomas R.", "kitchen_lead", "/staff/kitchen"),
    "helena": ("Helena M.", "shelter_manager", "/staff/tonight"),
    "samir": ("Samir B.", "outreach_worker", "/outreach/"),
}


@pytest.fixture
def demo(db, settings):
    settings.DEMO_MODE = True
    call_command("seed_demo")


@pytest.mark.parametrize("persona", PERSONAS)
def test_each_persona_gets_the_right_role_and_first_page(demo, client, persona):
    name, role, first_page = PERSONAS[persona]
    answer = client.post(LOGIN, {"persona": persona}, content_type="application/json")
    assert (answer.status_code, answer.json()) == (200, {"lands_on": first_page})
    me = client.get("/api/v1/me").json()
    assert me["name"] == name
    assert [held["role"] for held in me["roles"]] == [role]


def test_unknown_persona_is_refused(demo, client):
    answer = client.post(LOGIN, {"persona": "root"}, content_type="application/json")
    assert answer.status_code == 400
    assert client.get("/api/v1/me").status_code == 401


def test_demo_login_does_not_exist_outside_demo_mode(demo, client, settings):
    settings.DEMO_MODE = False
    answer = client.post(LOGIN, {"persona": "dana"}, content_type="application/json")
    assert answer.status_code == 404


def test_a_demo_session_ends_when_demo_mode_is_switched_off(demo, client, settings):
    client.post(LOGIN, {"persona": "dana"}, content_type="application/json")
    settings.DEMO_MODE = False
    assert client.get("/api/v1/me").json()["code"] == "two_steps_needed"


def test_reset_restores_the_same_data_and_can_run_twice(demo, client):
    with rls.system():
        site = Site.objects.get(slug="harbour-street")
        Site.objects.filter(pk=site.pk).update(name="Changed")
        RoleAssignment.objects.update(role=Role.VOLUNTEER)
        before = RoleAssignment.objects.count()
    assert client.post("/api/v1/demo/reset").status_code == 204
    assert client.post("/api/v1/demo/reset").status_code == 204
    with rls.system():
        assert Site.objects.get(slug="harbour-street").name == "Harbour Street"
        assert Site.objects.get(slug="rowan-house").protected
        assert RoleAssignment.objects.count() == before == 9
        assert not RoleAssignment.objects.filter(role=Role.VOLUNTEER).exists()


def test_seeding_is_refused_outside_demo_mode(db, settings):
    settings.DEMO_MODE = False
    with pytest.raises(Exception, match="DEMO_MODE"):
        call_command("seed_demo")


def test_a_demo_visitor_cannot_add_a_phone_to_a_persona(demo, client):
    client.post(LOGIN, {"persona": "dana"}, content_type="application/json")
    answer = client.get("/_allauth/browser/v1/account/authenticators/totp")
    assert answer.status_code == 401


def test_reset_ends_what_visitors_added_and_keeps_accounts_from_the_command(demo, client):
    """The README tells people to make their own account. The API resets the demo when it starts."""
    create_staff(
        email="own@example.org",
        name="Invented",
        password="an-invented-long-password",
        role=Role.INTAKE_WORKER,
        organisation="havana-home-residence",
        site="harbour-street",
    )
    client.post(LOGIN, {"persona": "vera"}, content_type="application/json")
    body = {"name": "Visitor", "email": "visitor@example.org", "role": "auditor"}
    added = client.post(
        "/api/v1/people",
        {**body, "site": None, "until": None},
        content_type="application/json",
        headers={"idempotency-key": str(uuid4())},
    )
    assert added.status_code == 201
    assert client.post("/api/v1/demo/reset").status_code == 204

    assert not StaffUser.objects.filter(email="visitor@example.org").exists()
    assert not StaffUser.objects.get(pk=added.json()["id"]).is_active
    own = StaffUser.objects.get(email="own@example.org")
    assert own.is_active
    assert own.has_usable_password()
    with rls.system():
        assert own.assignments.filter(ends_at=None).count() == 1
        assert not RoleAssignment.objects.filter(staff_id=added.json()["id"]).exists()
