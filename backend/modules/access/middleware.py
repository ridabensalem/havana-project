from collections.abc import Callable

from django.contrib.auth import SESSION_KEY, logout
from django.http import HttpRequest, HttpResponse

from modules.access import sessions


def _by_itself(request: HttpRequest) -> bool:
    return (
        "X-Background" in request.headers
        or request.headers.get("Accept", "") == "text/event-stream"
    )


class EndOldSessions:
    """Signs people out in time.

    What a page does by itself is not activity. Such requests send X-Background. A browser
    cannot add that to a live stream, but a stream always asks for text/event-stream.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        if SESSION_KEY in request.session:
            if sessions.is_over(request):
                logout(request)
            elif not _by_itself(request):
                sessions.note_activity(request)
        return self.get_response(request)
