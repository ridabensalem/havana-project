"""Homes to rent, and guests who moved into one. For the case team."""

from typing import Any
from uuid import UUID

from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response

from modules.access.api import actor_of
from modules.cases import homes, moving, selectors
from modules.cases.home_serializers import (
    AtHomeSerializer,
    ChangeHomeSerializer,
    HomeFormSerializer,
    HomePageSerializer,
    HomesSerializer,
    LandlordAnswerSerializer,
    MoveInSerializer,
    PlanVisitSerializer,
    RentHelpSerializer,
    WriteVisitSerializer,
)
from modules.cases.serializers import SavedSerializer
from modules.cases.views import CaseView, read, saved
from modules.core.idempotency import KEY_HEADER, once


class HomesView(CaseView):
    @extend_schema(
        operation_id="homes",
        summary="Homes that are free, and guests of my teams who live in one",
        responses={200: HomesSerializer},
        tags=["homes"],
    )
    def get(self, request: Request) -> Response:
        return Response(HomesSerializer(homes.everything(actor_of(request))).data)

    @extend_schema(
        operation_id="addHome",
        summary="Add a home to rent",
        parameters=[KEY_HEADER],
        request=HomeFormSerializer,
        responses={201: SavedSerializer},
        tags=["homes"],
    )
    def post(self, request: Request) -> Response:
        body = read(HomeFormSerializer, request.data)
        return once(request, lambda: saved(moving.save_home(actor_of(request), body)))


class HomeView(CaseView):
    @extend_schema(
        operation_id="home",
        summary="One home and who applies. Other case teams are only a number",
        responses={200: HomePageSerializer},
        tags=["homes"],
    )
    def get(self, request: Request, home_ref: str) -> Response:
        actor = actor_of(request)
        return Response(HomePageSerializer(homes.one(actor, homes.home(actor, home_ref))).data)

    @extend_schema(
        operation_id="changeHome",
        summary="Change a home, or say that it is gone",
        request=ChangeHomeSerializer,
        responses={200: SavedSerializer},
        tags=["homes"],
    )
    def put(self, request: Request, home_ref: str) -> Response:
        actor = actor_of(request)
        home = homes.home(actor, home_ref)
        body = read(ChangeHomeSerializer, request.data)
        return Response(saved(moving.save_home(actor, body, home)))


class HomeApplicationsView(CaseView):
    @extend_schema(
        operation_id="planHomeVisit",
        summary="Plan a visit with a guest of my case teams",
        parameters=[KEY_HEADER],
        request=PlanVisitSerializer,
        responses={201: SavedSerializer},
        tags=["homes"],
    )
    def post(self, request: Request, home_ref: str) -> Response:
        actor = actor_of(request)
        home = homes.home(actor, home_ref)
        body = read(PlanVisitSerializer, request.data)
        case = selectors.team_case(actor, body["case"])
        return once(
            request, lambda: saved(moving.plan_visit(actor, home, case, body["day"], body["step"]))
        )


class ApplicationSentView(CaseView):
    @extend_schema(
        operation_id="applicationSent",
        summary="Write down that the application was sent",
        parameters=[KEY_HEADER],
        request=None,
        responses={200: SavedSerializer},
        tags=["homes"],
    )
    def post(self, request: Request, application_id: UUID) -> Response:
        actor = actor_of(request)
        row = homes.application(actor, application_id)

        def work() -> dict[str, Any]:
            moving.sent(actor, row)
            return saved(row)

        return once(request, work, status=200)


class ApplicationAnswerView(CaseView):
    @extend_schema(
        operation_id="landlordAnswered",
        summary="Write down what the landlord said",
        parameters=[KEY_HEADER],
        request=LandlordAnswerSerializer,
        responses={200: SavedSerializer},
        tags=["homes"],
    )
    def post(self, request: Request, application_id: UUID) -> Response:
        actor = actor_of(request)
        row = homes.application(actor, application_id)
        yes = read(LandlordAnswerSerializer, request.data)["yes"]

        def work() -> dict[str, Any]:
            moving.answered(actor, row, yes=yes)
            return saved(row)

        return once(request, work, status=200)


class ApplicationStopView(CaseView):
    @extend_schema(
        operation_id="stopApplication",
        summary="The guest no longer wants this home",
        parameters=[KEY_HEADER],
        request=None,
        responses={200: SavedSerializer},
        tags=["homes"],
    )
    def post(self, request: Request, application_id: UUID) -> Response:
        actor = actor_of(request)
        row = homes.application(actor, application_id)

        def work() -> dict[str, Any]:
            moving.stop(actor, row)
            return saved(row)

        return once(request, work, status=200)


class MoveInView(CaseView):
    @extend_schema(
        operation_id="moveIn",
        summary="The guest moves in. Only after the landlord said yes",
        parameters=[KEY_HEADER],
        request=MoveInSerializer,
        responses={201: SavedSerializer},
        tags=["homes"],
    )
    def post(self, request: Request, application_id: UUID) -> Response:
        actor = actor_of(request)
        row = homes.application(actor, application_id)
        body = read(MoveInSerializer, request.data)
        return once(request, lambda: saved(moving.move_in(actor, row, body)))


class TenancyView(CaseView):
    @extend_schema(
        operation_id="atHome",
        summary="Visits and rent help of a guest who moved into a home",
        responses={200: AtHomeSerializer},
        tags=["homes"],
    )
    def get(self, request: Request, tenancy_id: UUID) -> Response:
        actor = actor_of(request)
        row = homes.tenancy(actor, tenancy_id)
        return Response(AtHomeSerializer(homes.at_home(actor, row)).data)


class RentHelpView(CaseView):
    @extend_schema(
        operation_id="changeRentHelp",
        summary="Change the rent help from today",
        request=RentHelpSerializer,
        responses={200: SavedSerializer},
        tags=["homes"],
    )
    def put(self, request: Request, tenancy_id: UUID) -> Response:
        actor = actor_of(request)
        row = homes.tenancy(actor, tenancy_id)
        body = read(RentHelpSerializer, request.data)
        moving.change_help(actor, row, body["cents"], body["until"])
        return Response(saved(row))


class FollowUpView(CaseView):
    @extend_schema(
        operation_id="writeHomeVisit",
        summary="Write down a visit after moving in",
        parameters=[KEY_HEADER],
        request=WriteVisitSerializer,
        responses={200: SavedSerializer},
        tags=["homes"],
    )
    def post(self, request: Request, follow_up_id: UUID) -> Response:
        actor = actor_of(request)
        body = read(WriteVisitSerializer, request.data)
        return once(
            request,
            lambda: saved(moving.visited(actor, follow_up_id, body["result"], body["note"])),
            status=200,
        )
