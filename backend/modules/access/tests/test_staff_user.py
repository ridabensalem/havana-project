import pytest
from django.contrib.auth import authenticate, get_user_model
from django.db import IntegrityError
from django.test import RequestFactory

pytestmark = pytest.mark.django_db


def sign_in(email, password):
    request = RequestFactory().post("/", headers={"x-forwarded-for": "203.0.113.5"})
    return authenticate(request, email=email, password=password)


def test_staff_sign_in_with_email_in_any_letter_case():
    user = get_user_model().objects.create_user("Night.Worker@Example.org", "long-invented-pass")
    assert user.email == "night.worker@example.org"
    assert sign_in("NIGHT.worker@example.org", "long-invented-pass") == user


def test_password_is_not_stored_as_text():
    user = get_user_model().objects.create_user("a@example.org", "long-invented-pass")
    assert "long-invented-pass" not in user.password


def test_same_email_in_other_letter_case_is_refused_by_the_database():
    users = get_user_model().objects
    users.create_user("a@example.org", "long-invented-pass")
    with pytest.raises(IntegrityError):
        users.bulk_create([get_user_model()(email="A@example.org", name="Copy")])


def test_inactive_staff_cannot_sign_in():
    get_user_model().objects.create_user("a@example.org", "long-invented-pass", is_active=False)
    assert sign_in("a@example.org", "long-invented-pass") is None
