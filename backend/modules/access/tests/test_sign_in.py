import base64
import hashlib
import hmac
import struct
import time
from datetime import timedelta

import pytest
from allauth.mfa.models import Authenticator
from django.test import Client
from django.urls import Resolver404, resolve

from modules.access.models import AuditEvent, Role
from modules.access.tests.helpers import PASSWORD, signed_in
from modules.core import clock, rls

AUTH = "/_allauth/browser/v1"
LOGIN = f"{AUTH}/auth/login"
CODE = f"{AUTH}/auth/2fa/authenticate"
PHONE = f"{AUTH}/account/authenticators/totp"
RECOVERY = f"{AUTH}/account/authenticators/recovery-codes"
ME = "/api/v1/me"


def code_for(secret):
    digest = hmac.new(
        base64.b32decode(secret), struct.pack(">Q", int(time.time()) // 30), hashlib.sha1
    ).digest()
    start = digest[-1] & 15
    return f"{(struct.unpack('>I', digest[start : start + 4])[0] & 0x7FFFFFFF) % 10**6:06}"


def post(client, url, **body):
    return client.post(url, body, content_type="application/json")


def set_up_phone(client):
    secret = client.get(PHONE).json()["data"]["secret"]
    assert post(client, PHONE, code=code_for(secret)).status_code == 200
    return secret, client.get(RECOVERY).json()["data"]["unused_codes"]


def actions(world):
    from modules.access.api import load_actor

    with rls.acting(load_actor(world.staff(Role.AUDITOR)).context()):
        return list(AuditEvent.objects.order_by("id").values_list("action", flat=True))


def test_first_sign_in_opens_nothing_until_the_phone_is_set_up(world, client):
    user = world.staff(Role.INTAKE_WORKER)
    assert post(client, LOGIN, email=user.email, password=PASSWORD).status_code == 200
    assert client.get(ME).json()["code"] == "two_steps_needed"

    answer = client.get(PHONE).json()["data"]
    assert set(answer) == {"secret", "qr"}
    assert post(client, PHONE, code="000000").status_code == 400
    assert client.get(ME).status_code == 403

    set_up_phone(client)
    assert client.get(ME).status_code == 200


def test_next_sign_in_needs_password_and_code(world, client):
    user = world.staff(Role.INTAKE_WORKER)
    post(client, LOGIN, email=user.email, password=PASSWORD)
    _, recovery = set_up_phone(client)
    assert client.delete(f"{AUTH}/auth/session").status_code == 401
    assert client.get(ME).status_code == 401

    waiting = post(client, LOGIN, email=user.email.upper(), password=PASSWORD)
    assert waiting.status_code == 401
    pending = [flow["id"] for flow in waiting.json()["data"]["flows"] if flow.get("is_pending")]
    assert pending == ["mfa_authenticate"]
    assert client.get(ME).status_code == 401
    assert client.get(PHONE).status_code == 401, "a password alone cannot change the phone"

    assert post(client, CODE, code="000000").status_code == 400
    assert client.get(ME).status_code == 401
    assert post(client, CODE, code=recovery[0]).status_code == 200
    assert client.get(ME).status_code == 200

    client.delete(f"{AUTH}/auth/session")
    post(client, LOGIN, email=user.email, password=PASSWORD)
    assert post(client, CODE, code=recovery[0]).status_code == 400, "each code works once"


def test_phone_secret_is_encrypted_in_the_database(world, client):
    user = world.staff(Role.INTAKE_WORKER)
    post(client, LOGIN, email=user.email, password=PASSWORD)
    secret, _ = set_up_phone(client)
    for authenticator in Authenticator.objects.filter(user=user):
        assert secret not in str(authenticator.data)
        assert "seed" not in authenticator.data or authenticator.data["seed"].startswith("gAAAA")


def test_wrong_password_and_unknown_email_get_the_same_answer(world, client):
    user = world.staff(Role.INTAKE_WORKER)
    wrong = post(client, LOGIN, email=user.email, password="wrong")
    unknown = post(client, LOGIN, email="nobody@example.org", password="wrong")
    assert (wrong.status_code, wrong.json()) == (unknown.status_code, unknown.json())
    assert wrong.status_code == 400


def test_guessing_passwords_is_slowed_down(world, client):
    user = world.staff(Role.INTAKE_WORKER)
    for _ in range(5):
        post(client, LOGIN, email=user.email, password="wrong")
    assert post(client, LOGIN, email=user.email, password=PASSWORD).status_code != 200
    assert client.get(ME).status_code == 401


def test_sign_in_needs_a_csrf_token(world):
    strict = Client(enforce_csrf_checks=True, headers={"x-forwarded-for": "203.0.113.5"})
    assert post(strict, LOGIN, email="a@example.org", password="x").status_code == 403


@pytest.mark.parametrize(
    "path",
    [
        "auth/signup",
        "auth/password/request",
        "auth/password/reset",
        "auth/2fa/trust",
        "account/email",
        "account/password/change",
        "account/authenticators",
    ],
)
def test_unused_login_addresses_do_not_exist(path):
    with pytest.raises(Resolver404):
        resolve(f"{AUTH}/{path}")


@pytest.mark.parametrize(("method", "url"), [("delete", PHONE), ("post", RECOVERY)])
def test_phone_and_recovery_codes_cannot_be_removed_or_replaced(world, method, url):
    client = signed_in(world.staff(Role.INTAKE_WORKER))
    assert getattr(client, method)(url).status_code == 405


def test_phone_can_only_be_set_up_soon_after_signing_in(world, client, monkeypatch):
    user = world.staff(Role.INTAKE_WORKER)
    post(client, LOGIN, email=user.email, password=PASSWORD)
    now = clock.real_now()
    session = client.session
    session["shared_computer"] = False
    session.save()
    monkeypatch.setattr(clock, "real_now", lambda: now + timedelta(minutes=29))
    assert client.get(PHONE).status_code == 200
    monkeypatch.setattr(clock, "real_now", lambda: now + timedelta(minutes=31))
    assert client.get(PHONE).json()["code"] == "sign_in_again"


def test_recovery_codes_are_shown_once(world, client):
    user = world.staff(Role.INTAKE_WORKER)
    post(client, LOGIN, email=user.email, password=PASSWORD)
    _, codes = set_up_phone(client)
    assert len(codes) == 10
    assert codes[0] not in client.get(RECOVERY).content.decode()


def test_signing_in_and_out_is_recorded(world, client):
    user = world.staff(Role.INTAKE_WORKER)
    post(client, LOGIN, email=user.email, password="wrong")
    post(client, LOGIN, email=user.email, password=PASSWORD)
    set_up_phone(client)
    client.delete(f"{AUTH}/auth/session")
    assert set(actions(world)) == {"sign_in_failed", "signed_in", "two_steps_set_up", "signed_out"}


class TestTimeWithoutActivity:
    @pytest.fixture
    def later(self, monkeypatch):
        start = clock.real_now()

        def move(**time_passed):
            monkeypatch.setattr(clock, "real_now", lambda: start + timedelta(**time_passed))

        move(seconds=0)
        return move

    def test_shared_computer_is_signed_out_after_ten_minutes(self, world, later):
        client = signed_in(world.staff(Role.INTAKE_WORKER))
        later(minutes=9)
        assert client.get(ME).status_code == 200
        later(minutes=18)
        assert client.get(ME).status_code == 200, "activity starts the ten minutes again"
        later(minutes=28, seconds=30)
        assert client.get(ME).status_code == 401

    def test_requests_the_page_makes_by_itself_are_not_activity(self, world, later):
        client = signed_in(world.staff(Role.INTAKE_WORKER))
        later(minutes=6)
        assert client.get(ME, headers={"x-background": "1"}).status_code == 200
        later(minutes=11)
        assert client.get(ME).status_code == 401

    def test_frozen_demo_clock_does_not_stop_it(self, world, later, settings):
        settings.DEMO_MODE, settings.DEMO_CLOCK = True, "frozen"
        client = signed_in(world.staff(Role.INTAKE_WORKER))
        later(minutes=11)
        assert client.get(ME).status_code == 401

    def test_own_computer_stays_signed_in_for_twelve_hours_at_most(self, world, later):
        client = signed_in(world.staff(Role.INTAKE_WORKER))
        body = {"shared_computer": False}
        answer = client.put("/api/v1/session", body, content_type="application/json")
        assert answer.status_code == 204
        later(hours=11, minutes=59)
        assert client.get(ME).status_code == 200
        later(hours=12, minutes=1)
        assert client.get(ME).status_code == 401
