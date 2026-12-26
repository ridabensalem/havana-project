from typing import Any
from zoneinfo import ZoneInfo

from django.http import Http404
from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response

from modules.access.api import Actor, HasRole, Role, SiteName, StaffView, actor_of, other_sites
from modules.beds import registration
from modules.beds.serializers import (
    ConsentOptionsSerializer,
    DraftSerializer,
    MatchesSerializer,
    Plain,
    RegisteredSerializer,
    RegistrationSerializer,
    SuggestionsSerializer,
    read,
)
from modules.beds.suggestions import Suggestion
from modules.core import clock
from modules.core.idempotency import KEY_HEADER, once
from modules.guests import api as guests


class IntakeView(StaffView):
    """Names are sent in the body, never in the address, so they stay out of logs."""

    policy = HasRole(Role.INTAKE_WORKER)

    def form(
        self, request: Request, serializer: type[Plain]
    ) -> tuple[Actor, SiteName, dict[str, Any]]:
        form = read(serializer, request.data)
        actor = actor_of(request)
        site = actor.site(form["site"], Role.INTAKE_WORKER)
        if site is None:
            raise Http404
        return actor, site, form


def shown(item: Suggestion, where: SiteName, here: SiteName) -> dict[str, Any]:
    return {
        "beds": item.beds,
        "room": item.beds[0].room_name,
        "site": where.name,
        "elsewhere": where.id != here.id,
        "ready": not any(bed.cleaning for bed in item.beds),
        "good": item.good,
        "bad": item.bad,
    }


class ConsentOptionsView(IntakeView):
    @extend_schema(
        operation_id="consentOptions",
        summary="What a guest can agree to share today, with whom and until when",
        responses={200: ConsentOptionsSerializer},
        tags=["guests"],
    )
    def get(self, request: Request) -> Response:
        actor = actor_of(request)
        site = next(s for held in actor.held if held.role == Role.INTAKE_WORKER for s in held.sites)
        today = clock.now().astimezone(ZoneInfo(site.timezone)).date()
        options = [
            {
                "purpose": option.purpose,
                "recipient": option.recipient,
                "ends_on": guests.end_date(option.purpose, today),
            }
            for option in guests.OPTIONS
        ]
        shelters = 1 + len(other_sites(site.id))
        return Response(ConsentOptionsSerializer({"shelters": shelters, "options": options}).data)


class DuplicateCheckView(IntakeView):
    @extend_schema(
        operation_id="checkDuplicates",
        summary="Guests who may be the same person, with the reasons. Changes nothing",
        request=DraftSerializer,
        responses={200: MatchesSerializer},
        tags=["guests"],
    )
    def post(self, request: Request) -> Response:
        actor, site, form = self.form(request, DraftSerializer)
        matches = []
        for match in registration.duplicate_check(actor, site, form):
            last = None
            if match.last_stay and match.last_site:
                zone = ZoneInfo(match.last_site.timezone)
                last = {
                    "site": match.last_site.name,
                    "on": match.last_stay.astimezone(zone).date(),
                }
            matches.append(
                {
                    "guest": match.known.guest_id,
                    "nickname": match.known.nickname,
                    "birth_year": match.known.birth_year,
                    "birth_year_about": match.known.birth_year_about,
                    "speaks": match.known.speaks,
                    "here": match.here,
                    "last_stay": last,
                    "reasons": match.known.reasons,
                }
            )
        return Response(MatchesSerializer({"matches": matches}).data)


class SuggestionsView(IntakeView):
    @extend_schema(
        operation_id="suggestBeds",
        summary="Up to three beds that suit someone, with reasons for and against",
        request=DraftSerializer,
        responses={200: SuggestionsSerializer},
        tags=["beds"],
    )
    def post(self, request: Request) -> Response:
        _, site, form = self.form(request, DraftSerializer)
        found = [shown(item, where, site) for item, where in registration.suggest(site, form)]
        return Response(SuggestionsSerializer({"suggestions": found}).data)


class GuestsView(IntakeView):
    @extend_schema(
        operation_id="registerGuest",
        summary="Save a guest with consent, family and beds: everything or nothing",
        parameters=[KEY_HEADER],
        request=RegistrationSerializer,
        responses={201: RegisteredSerializer},
        tags=["guests"],
    )
    def post(self, request: Request) -> Response:
        actor, site, form = self.form(request, RegistrationSerializer)
        return once(
            request,
            lambda: dict(RegisteredSerializer(registration.register(actor, site, form)).data),
        )
