"""What every endpoint for visitors shares. Nobody signs in, so nobody has rights to check."""

from typing import Any

from django.db import transaction
from django.http import HttpRequest
from django.http.response import HttpResponseBase
from rest_framework.request import Request
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView

from modules.core import rls


class VisitorForms(SimpleRateThrottle):
    """All forms of one visitor together."""

    scope = "visitor_forms"

    def get_cache_key(self, request: Request, view: APIView) -> str:
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}

    def forget(self, request: Request, view: APIView) -> None:
        self.cache.delete(self.get_cache_key(request, view))


class VisitorLookups(VisitorForms):
    """Receipt numbers and links must not be found by trying them all."""

    scope = "visitor_lookups"


class VisitorView(APIView):
    """One transaction per request. An error answer undoes everything.

    The system reads and writes for visitors, because they have no rights in the database.
    So a serializer of such a view names every field, and never an id, a guest or a shelter
    with a secret address. See docs/decisions/0011-public-site.md.
    """

    authentication_classes = ()

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        with rls.system():
            response = super().dispatch(request, *args, **kwargs)
            if getattr(response, "exception", False):
                transaction.set_rollback(True)
            return response
