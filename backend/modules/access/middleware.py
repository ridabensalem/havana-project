from collections.abc import Callable

from django.contrib.auth import SESSION_KEY, logout
from django.http import HttpRequest, HttpResponse

from modules.access import sessions


class EndOldSessions:
    """Signs people out in time. Requests a page makes by itself send X-Background."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        if SESSION_KEY in request.session:
            if sessions.is_over(request):
                logout(request)
            elif "X-Background" not in request.headers:
                sessions.note_activity(request)
        return self.get_response(request)
