"""Connects django-allauth and Django sign-in events to our session rules and audit events."""

from typing import Any

from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver
from django.http import HttpRequest

from modules.access import sessions
from modules.access.models import StaffUser
from modules.access.services import record_for_staff


@receiver(user_logged_in)
def signed_in(request: HttpRequest, user: StaffUser, **_: Any) -> None:
    sessions.start(request)
    record_for_staff("signed_in", user)


@receiver(user_logged_out)
def signed_out(user: StaffUser | None, **_: Any) -> None:
    if user is not None:
        record_for_staff("signed_out", user)


@receiver(user_login_failed)
def sign_in_failed(credentials: dict[str, Any], **_: Any) -> None:
    email = str(credentials.get("email") or "").lower()
    user = StaffUser.objects.filter(email=email).first()
    if user:  # An unknown address is not recorded, because it may belong to anyone.
        record_for_staff("sign_in_failed", user)
