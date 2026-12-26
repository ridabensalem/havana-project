import json
from http import HTTPStatus
from typing import Any

import qrcode
from allauth.headless.mfa.views import ManageRecoveryCodesView, ManageTOTPView
from django.contrib.auth import login, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse, HttpResponseNotAllowed, JsonResponse
from django.http.response import HttpResponseBase
from django.views import View
from drf_spectacular.utils import extend_schema
from rest_framework.generics import ListAPIView
from rest_framework.pagination import CursorPagination
from rest_framework.request import Request
from rest_framework.response import Response

from modules.access import accounts, demo, selectors, sessions
from modules.access.models import AuditEvent, Role, StaffUser
from modules.access.policies import AnyStaff, HasRole, actor_of
from modules.access.serializers import (
    AuditEventSerializer,
    AuditFiltersSerializer,
    AuditQuerySerializer,
    DemoLoginSerializer,
    FirstPageSerializer,
    MeSerializer,
    SessionSerializer,
)
from modules.access.services import record_for_staff
from modules.access.staff_view import StaffView
from modules.core import clock
from modules.core.errors import error_body
from modules.core.views import DemoView


class MeView(StaffView):
    policy = AnyStaff()

    @extend_schema(
        operation_id="me",
        summary="Who is signed in, and their roles",
        responses={200: MeSerializer},
        tags=["access"],
    )
    def get(self, request: Request) -> Response:
        actor = actor_of(request)
        me = {
            "name": actor.name,
            "roles": actor.held,
            "shared_computer": sessions.is_shared(request._request),
        }
        return Response(MeSerializer(me).data)


class SessionView(StaffView):
    policy = AnyStaff()

    @extend_schema(
        operation_id="setSharedComputer",
        summary="Say whether others use this computer",
        request=SessionSerializer,
        responses={204: None},
        tags=["access"],
    )
    def put(self, request: Request) -> Response:
        body = SessionSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        sessions.set_shared(request._request, body.validated_data["shared_computer"])
        return Response(status=204)


class NewestFirst(CursorPagination):
    ordering = ("-at", "-id")
    page_size = 50
    # Many events can have the same time, above all in the demo, where the clock stands still.
    offset_cutoff = None  # type: ignore[assignment]


class AuditEventsView(StaffView, ListAPIView[AuditEvent]):
    policy = HasRole(Role.AUDITOR)
    serializer_class = AuditEventSerializer
    pagination_class = NewestFirst
    queryset = selectors.audit_events()

    @extend_schema(
        operation_id="auditEvents",
        summary="Who did what, newest first",
        parameters=[AuditQuerySerializer],
        tags=["access"],
    )
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[AuditEvent]:
        query = AuditQuerySerializer(data=self.request.query_params)
        query.is_valid(raise_exception=True)
        return selectors.filtered_events(actor_of(self.request), query.validated_data)


class AuditFiltersView(StaffView):
    policy = HasRole(Role.AUDITOR)

    @extend_schema(
        operation_id="auditFilters",
        summary="What the audit trail can be filtered by",
        responses={200: AuditFiltersSerializer},
        tags=["access"],
    )
    def get(self, request: Request) -> Response:
        return Response(AuditFiltersSerializer(selectors.audit_filters(actor_of(request))).data)


class DemoLoginView(DemoView):
    @extend_schema(
        operation_id="demoLogin",
        summary="Sign in as an invented staff member, without a code (demo mode only)",
        request=DemoLoginSerializer,
        responses={200: FirstPageSerializer},
        tags=["demo"],
    )
    def post(self, request: Request) -> Response:
        body = DemoLoginSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        user, first_page = demo.find_persona(body.validated_data["persona"])
        login(request._request, user)
        request._request.session[sessions.DEMO_PERSONA] = str(user.pk)
        return Response({"lands_on": first_page})


class JustSignedIn:
    """Phone set-up and recovery codes: only these methods, and only soon after signing in.

    Someone who finds an open computer must not be able to add their own phone.
    """

    http_method_names: tuple[str, ...]
    with_first_password = False

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        if (request.method or "").lower() not in self.http_method_names:
            return HttpResponseNotAllowed([name.upper() for name in self.http_method_names])
        if not sessions.signed_in_just_now(request):
            return JsonResponse(error_body("sign_in_again", "Sign in again first."), status=401)
        assert isinstance(request.user, StaffUser)  # noqa: S101 Checked in the line above.
        needed = request.user.first_password_until
        if needed and needed < clock.real_now():
            text = "This first password is too old. Ask an admin for a new one."
            return JsonResponse(error_body("first_password_over", text), status=403)
        if bool(needed) != self.with_first_password:
            text = "Choose your own password first."
            return JsonResponse(error_body("new_password_needed", text), status=403)
        answer: HttpResponseBase = super().dispatch(request, *args, **kwargs)  # type: ignore[misc]
        return answer


class PhoneView(JustSignedIn, ManageTOTPView):  # type: ignore[misc]
    """Set up an authenticator app. It cannot be removed here."""

    http_method_names = ("get", "post")

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        answer: HttpResponse = super().get(request, *args, **kwargs)
        if answer.status_code != HTTPStatus.NOT_FOUND:
            return answer
        # django-allauth answers 404 with a new secret. Give the page what it can draw.
        meta = json.loads(answer.content)["meta"]
        return JsonResponse(
            {
                "status": 200,
                "data": {"secret": meta["secret"], "qr": _qr(meta["totp_url"])},
            }
        )

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        answer: HttpResponse = super().post(request, *args, **kwargs)
        # The person has just typed a code from the phone, so both steps are done.
        if answer.status_code == HTTPStatus.OK and isinstance(request.user, StaffUser):
            sessions.mark_two_steps_done(request, request.user)
            record_for_staff("two_steps_set_up", request.user)
        return answer


class RecoveryCodesView(JustSignedIn, ManageRecoveryCodesView):  # type: ignore[misc]
    """Shows the codes made during set-up. New ones cannot be made here yet."""

    http_method_names = ("get",)


class OwnPasswordView(JustSignedIn, View):
    """The first page for someone who got a password from an admin."""

    http_method_names = ("post",)
    with_first_password = True

    def post(self, request: HttpRequest) -> HttpResponse:
        user = request.user
        assert isinstance(user, StaffUser)  # noqa: S101 Checked in JustSignedIn.
        try:
            password = str(json.loads(request.body)["password"])
        except (ValueError, KeyError, TypeError):
            return JsonResponse(error_body("invalid", "Send a password."), status=400)
        if user.check_password(password):
            return JsonResponse(error_body("same_password", "Choose another one."), status=400)
        try:
            validate_password(password, user)
        except ValidationError:
            return JsonResponse(error_body("weak_password", "Too easy to guess."), status=400)
        accounts.choose_password(user, password)
        update_session_auth_hash(request, user)
        record_for_staff("password_chosen", user)
        return HttpResponse(status=204)


def _qr(text: str) -> dict[str, Any]:
    """The QR code as one SVG path, one unit per square."""
    code = qrcode.QRCode(border=0, error_correction=qrcode.constants.ERROR_CORRECT_M)
    code.add_data(text)
    code.make()
    rows = code.get_matrix()
    path = "".join(
        f"M{x} {y}h1v1h-1z" for y, row in enumerate(rows) for x, dark in enumerate(row) if dark
    )
    return {"size": len(rows), "path": path}
