"""What we remember about a signed-in session, and when it ends."""

from datetime import timedelta

from allauth.account.internal.flows.login import get_authentication_records
from django.conf import settings
from django.http import HttpRequest

from modules.access.models import StaffUser
from modules.core import clock

SHARED_COMPUTER_LIMIT = timedelta(minutes=10)
LONGEST_SESSION = timedelta(hours=12)
# Saves at most this often, so that reading pages does not write to the database each time.
SAVE_EVERY = timedelta(seconds=15)

# Long enough to install an authenticator app.
SET_UP_LIMIT = timedelta(minutes=30)

TWO_STEPS_DONE = "two_steps_done"
DEMO_PERSONA = "demo_persona"
_SHARED = "shared_computer"
_STARTED = "started_at"
_ACTIVE = "active_at"


def start(request: HttpRequest) -> None:
    """A computer counts as shared until the person says otherwise. That is the safe choice."""
    now = clock.real_now().timestamp()
    request.session.update({_STARTED: now, _ACTIVE: now, _SHARED: True})


def set_shared(request: HttpRequest, shared: bool) -> None:
    request.session[_SHARED] = shared


def is_shared(request: HttpRequest) -> bool:
    return bool(request.session.get(_SHARED, True))


def is_over(request: HttpRequest) -> bool:
    now = clock.real_now().timestamp()
    session = request.session
    if now - session.get(_STARTED, 0) > LONGEST_SESSION.total_seconds():
        return True
    idle = now - session.get(_ACTIVE, 0)
    return bool(is_shared(request) and idle > SHARED_COMPUTER_LIMIT.total_seconds())


def note_activity(request: HttpRequest) -> None:
    now = clock.real_now().timestamp()
    if now - request.session.get(_ACTIVE, 0) > SAVE_EVERY.total_seconds():
        request.session[_ACTIVE] = now


def mark_two_steps_done(request: HttpRequest, user: StaffUser) -> None:
    """After setting up a phone. The person has just typed a code from it."""
    request.session[TWO_STEPS_DONE] = str(user.pk)


def two_steps_done(request: HttpRequest, user: StaffUser) -> bool:
    session = request.session
    if settings.DEMO_MODE and session.get(DEMO_PERSONA) == str(user.pk):
        return True
    if session.get(TWO_STEPS_DONE) == str(user.pk):
        return True
    return any(record["method"] == "mfa" for record in get_authentication_records(request, user))


def signed_in_just_now(request: HttpRequest) -> bool:
    """True soon after a real password sign-in. Never true for a demo session."""
    user = request.user
    if not isinstance(user, StaffUser):
        return False
    earliest = clock.real_now().timestamp() - SET_UP_LIMIT.total_seconds()
    return any(record["at"] >= earliest for record in get_authentication_records(request, user))
