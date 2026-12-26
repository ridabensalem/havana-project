from typing import Any

from django.db import transaction
from django.http import HttpRequest
from django.http.response import HttpResponseBase
from rest_framework.request import Request
from rest_framework.views import APIView

from modules.access import sessions
from modules.access.models import StaffUser
from modules.access.selectors import load_actor
from modules.core import rls
from modules.core.errors import ApiError


class StaffView(APIView):
    """Base for every endpoint that staff use.

    One transaction per request. The database learns who is asking right after sign-in is
    checked, and before the policy runs. An error answer undoes everything.
    """

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        with rls.acting(rls.NOBODY):
            response = super().dispatch(request, *args, **kwargs)
            if getattr(response, "exception", False):
                transaction.set_rollback(True)
            return response

    def perform_authentication(self, request: Request) -> None:
        user = request.user
        if not isinstance(user, StaffUser):
            raise ApiError("not_authenticated", "Sign in first.", status=401)
        if user.first_password_until:
            raise ApiError("new_password_needed", "Choose your own password first.", status=403)
        if not sessions.two_steps_done(request._request, user):
            raise ApiError("two_steps_needed", "Set up your phone first.", status=403)
        actor = load_actor(user)
        if not actor.held:
            raise ApiError("no_role", "You have no role today. Ask your manager.", status=403)
        request.actor = actor  # type: ignore[attr-defined]
        rls.switch(actor.context())
