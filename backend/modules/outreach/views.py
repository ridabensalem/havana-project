from uuid import UUID

from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response

from modules.access.api import HasRole, Role, StaffView, actor_of
from modules.beds.api import BED_ROLES
from modules.core.errors import ApiError
from modules.outreach import selectors, services
from modules.outreach.serializers import (
    BedRequestsSerializer,
    CurrentPlanSerializer,
    OutreachTonightSerializer,
    SyncDescriptionSerializer,
    SyncedSerializer,
    SyncSerializer,
)


class CurrentPlanView(StaffView):
    policy = HasRole(Role.INTAKE_WORKER, Role.SHELTER_MANAGER, Role.OUTREACH_WORKER)

    @extend_schema(
        operation_id="currentColdPlan",
        summary="The cold night plan that is open now, if there is one",
        responses={200: CurrentPlanSerializer},
        tags=["cold nights"],
    )
    def get(self, request: Request) -> Response:
        return Response(CurrentPlanSerializer({"plan": selectors.current_plan()}).data)


class TonightView(StaffView):
    policy = HasRole(Role.OUTREACH_WORKER)

    @extend_schema(
        operation_id="outreachTonight",
        summary="Whom this team met in the last day, and what the shelters answered",
        responses={200: OutreachTonightSerializer},
        tags=["outreach"],
    )
    def get(self, request: Request) -> Response:
        return Response(OutreachTonightSerializer(selectors.tonight(actor_of(request))).data)


class SyncView(StaffView):
    policy = HasRole(Role.OUTREACH_WORKER)

    @extend_schema(
        operation_id="syncActions",
        summary="Send what a phone wrote down. Sending it again is harmless",
        request=SyncDescriptionSerializer,
        responses={200: SyncedSerializer},
        tags=["outreach"],
    )
    def post(self, request: Request) -> Response:
        body = SyncSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        actor = actor_of(request)
        if str(body.validated_data["staff"]) != actor.staff_id:
            raise ApiError("someone_else", "These records belong to someone else.", status=409)
        results = services.sync(actor, body.validated_data["actions"])
        # Together, so that a phone deletes a sent record only when it has the newest list.
        answer = {"results": results, "tonight": selectors.tonight(actor)}
        return Response(SyncedSerializer(answer).data)


class RequestsView(StaffView):
    policy = HasRole(*BED_ROLES)

    @extend_schema(
        operation_id="bedRequests",
        summary="Outreach teams that wait for a bed from my shelter",
        responses={200: BedRequestsSerializer},
        tags=["outreach"],
    )
    def get(self, request: Request) -> Response:
        found = selectors.requests(actor_of(request))
        return Response(BedRequestsSerializer({"requests": found}).data)


class NoBedView(StaffView):
    policy = HasRole(*BED_ROLES)

    @extend_schema(
        operation_id="noBedTonight",
        summary="Tell the team that my shelter has no bed tonight",
        request=None,
        responses={204: None},
        tags=["outreach"],
    )
    def post(self, request: Request, ask_id: UUID) -> Response:
        services.no_bed(actor_of(request), ask_id)
        return Response(status=204)
