"""One shape for every error: code, message, fields, details."""

from typing import Any

from django.http import Http404, HttpRequest, JsonResponse
from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

MESSAGES = {
    "invalid": "Some answers need another look.",
    "not_authenticated": "Sign in first.",
    "permission_denied": "Your role does not allow this.",
    "not_found": "We could not find this.",
    "throttled": "Too many tries. Wait a moment and try again.",
    "server_error": "Something went wrong on our side. Try again.",
}


def error_body(
    code: str,
    message: str,
    fields: dict[str, Any] | None = None,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {"code": code, "message": message, "fields": fields or {}, "details": details or {}}


class ApiError(exceptions.APIException):
    """Raise this from services when a rule refuses an action."""

    def __init__(
        self, code: str, message: str, status: int = 400, details: dict[str, Any] | None = None
    ) -> None:
        super().__init__(detail=message, code=code)
        self.status_code = status
        self.code = code
        self.message = message
        self.details = details or {}


def exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    response = drf_exception_handler(exc, context)
    if response is None:
        return None  # Django logs it and answers with server_error below.

    if isinstance(exc, ApiError):
        response.data = error_body(exc.code, exc.message, details=exc.details)
    elif isinstance(exc, exceptions.ValidationError):
        detail: Any = exc.detail
        fields = detail if isinstance(detail, dict) else {"non_field_errors": detail}
        response.data = error_body("invalid", MESSAGES["invalid"], fields=fields)
    else:
        code = "not_found" if isinstance(exc, Http404) else getattr(exc, "default_code", "error")
        fallback = str(getattr(exc, "detail", MESSAGES["server_error"]))
        response.data = error_body(code, MESSAGES.get(code, fallback))
    return response


def not_found(request: HttpRequest, exception: Exception) -> JsonResponse:
    return JsonResponse(error_body("not_found", MESSAGES["not_found"]), status=404)


def server_error(request: HttpRequest) -> JsonResponse:
    return JsonResponse(error_body("server_error", MESSAGES["server_error"]), status=500)
