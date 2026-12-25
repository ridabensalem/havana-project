from django.conf import settings
from django.http import Http404
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from modules.core import selectors
from modules.core.serializers import HealthSerializer


def _state(works: bool) -> str:
    return "ok" if works else "error"


class HealthView(APIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)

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


class DemoView(APIView):
    """Base for addresses that exist only in demo mode.

    No login and no CSRF token, because the design check calls them directly.
    """

    authentication_classes = ()
    permission_classes = (AllowAny,)
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "demo"

    def initial(self, request: Request, *args: object, **kwargs: object) -> None:
        if not settings.DEMO_MODE:
            raise Http404
        super().initial(request, *args, **kwargs)


class DemoResetView(DemoView):
    @extend_schema(
        operation_id="demoReset",
        summary="Restore the invented data (demo mode only)",
        request=None,
        responses={204: None},
        tags=["demo"],
    )
    def post(self, request: Request) -> Response:
        # There is no data yet. Step 4 restores design/demo-data.json here.
        return Response(status=204)
