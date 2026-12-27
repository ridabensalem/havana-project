from django.conf import settings
from django.http import Http404
from django.middleware.csrf import get_token
from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from modules.core import demo, selectors
from modules.core.policies import Public
from modules.core.serializers import HealthSerializer, SettingsSerializer
from modules.core.visitors import VisitorForms, VisitorLookups


def _state(works: bool) -> str:
    return "ok" if works else "error"


class HealthView(APIView):
    authentication_classes = ()
    policy = Public("Used to check whether the system runs.")

    @extend_schema(
        operation_id="health",
        summary="Say whether the database and Redis answer",
        responses={200: HealthSerializer, 503: HealthSerializer},
        tags=["core"],
    )
    def get(self, request: Request) -> Response:
        database, redis = selectors.database_works(), selectors.redis_works()
        healthy = database and redis
        body = {"status": _state(healthy), "database": _state(database), "redis": _state(redis)}
        return Response(body, status=200 if healthy else 503)


class SettingsView(APIView):
    authentication_classes = ()
    policy = Public("The sign-in page needs it before anyone has signed in.")

    @extend_schema(
        operation_id="settings",
        summary="What an app must know before sign in. Also sets the CSRF cookie",
        responses={200: SettingsSerializer},
        tags=["core"],
    )
    def get(self, request: Request) -> Response:
        get_token(request._request)
        return Response({"demo": settings.DEMO_MODE})


class DemoView(APIView):
    """Base for addresses that exist only in demo mode.

    No login and no CSRF token, because the design check calls them directly.
    """

    authentication_classes = ()
    policy = Public("Exists only in demo mode, with invented data.")
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "demo"

    def initial(self, request: Request, *args: object, **kwargs: object) -> None:
        if not settings.DEMO_MODE:
            raise Http404
        super().initial(request, *args, **kwargs)


class DemoResetView(DemoView):
    throttle_scope = "demo_reset"

    @extend_schema(
        operation_id="demoReset",
        summary="Restore the invented data (demo mode only)",
        request=None,
        responses={204: None},
        tags=["demo"],
    )
    def post(self, request: Request) -> Response:
        demo.reset()
        for limit in (VisitorForms(), VisitorLookups()):
            limit.forget(request, self)
        return Response(status=204)
