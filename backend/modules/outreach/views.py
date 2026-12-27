from typing import Any
from uuid import UUID

from django.http import Http404
from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response

from modules.access.api import HasRole, Role, StaffView, actor_of
from modules.beds import api as beds
from modules.beds.api import BED_ROLES
from modules.core import clock, rls
from modules.core.errors import ApiError
from modules.outreach import cold_night, night_view, rides, selectors, services
from modules.outreach.serializers import (
    BedRequestsSerializer,
    ColdNightSerializer,
    CountExtraBedsSerializer,
    CurrentPlanSerializer,
    ExtraBedsSerializer,
    OutreachTonightSerializer,
    PlanReasonSerializer,
    PlanRideSerializer,
    SyncDescriptionSerializer,
    SyncedSerializer,
    SyncSerializer,
    TeamRidePlanSerializer,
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
        services.note_seen()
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
        services.note_seen()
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


def _read(serializer: type[Any], request: Request) -> dict[str, Any]:
    body = serializer(data=request.data)
    body.is_valid(raise_exception=True)
    return dict(body.validated_data)


class ManagerView(StaffView):
    policy = HasRole(Role.SHELTER_MANAGER)

    def organisation(self, request: Request) -> str:
        return night_view.organisation_of_manager(actor_of(request))


class ColdNightView(ManagerView):
    @extend_schema(
        operation_id="coldNight",
        summary="Tonight: the plan, the forecast, the promise, the beds and the teams",
        responses={200: ColdNightSerializer},
        tags=["cold nights"],
    )
    def get(self, request: Request) -> Response:
        return Response(ColdNightSerializer(night_view.tonight(actor_of(request))).data)


class OpenPlanView(ManagerView):
    @extend_schema(
        operation_id="openColdPlan",
        summary="Open the cold night plan by hand, with a reason, and tell the teams",
        request=PlanReasonSerializer,
        responses={204: None},
        tags=["cold nights"],
    )
    def post(self, request: Request) -> Response:
        reason = _read(PlanReasonSerializer, request)["reason"]
        cold_night.open_by_hand(actor_of(request), self.organisation(request), reason)
        return Response(status=204)


class ClosePlanView(ManagerView):
    @extend_schema(
        operation_id="closeColdPlan",
        summary="Close this plan early, with a reason, and tell the teams",
        request=PlanReasonSerializer,
        responses={204: None},
        tags=["cold nights"],
    )
    def post(self, request: Request, plan_id: UUID) -> Response:
        reason = _read(PlanReasonSerializer, request)["reason"]
        cold_night.close_by_hand(actor_of(request), self.organisation(request), plan_id, reason)
        return Response(status=204)


class RideView(ManagerView):
    @extend_schema(
        operation_id="teamRide",
        summary="Who can come along with this team, and which shelters have beds",
        responses={200: TeamRidePlanSerializer},
        tags=["cold nights"],
    )
    def get(self, request: Request, team_id: UUID) -> Response:
        found = rides.ride(self.organisation(request), team_id)
        return Response(TeamRidePlanSerializer(found).data)

    @extend_schema(
        operation_id="planRide",
        summary="Bring these people to a shelter. It replaces the ride of this team",
        request=PlanRideSerializer,
        responses={204: None},
        tags=["cold nights"],
    )
    def post(self, request: Request, team_id: UUID) -> Response:
        body = _read(PlanRideSerializer, request)
        rides.plan_ride(
            actor_of(request),
            self.organisation(request),
            team_id,
            contact_ids=body["people"],
            slug=body["to"],
            arrives=body["arrives"],
        )
        return Response(status=204)


class _ExtraBeds(ManagerView):
    def site(self, request: Request, slug: str) -> Any:
        site = actor_of(request).site(slug, Role.SHELTER_MANAGER)
        if site is None:
            raise Http404
        return site

    def answer(self, request: Request, slug: str) -> Response:
        site = self.site(request, slug)
        with rls.system():
            extra = beds.beds_tonight([site.id])[site.id].extra
            is_open = cold_night.open_plan(site.organisation_id) is not None
        found = {
            "now": clock.now(),
            "timezone": site.timezone,
            "site": site.name,
            "plan_is_open": is_open,
            **(
                vars(extra)
                if extra
                else {"place": None, "at_most": 0, "ready": 0, "taken": 0, "on_board": False}
            ),
        }
        return Response(ExtraBedsSerializer(found).data)

    def need_plan(self, site: Any) -> None:
        with rls.system():
            if cold_night.open_plan(site.organisation_id) is None:
                raise ApiError("no_plan", "Open the cold night plan first.", status=409)


class ExtraBedsView(_ExtraBeds):
    @extend_schema(
        operation_id="extraBeds",
        summary="The extra beds of my shelter tonight",
        responses={200: ExtraBedsSerializer},
        tags=["cold nights"],
    )
    def get(self, request: Request, slug: str) -> Response:
        return self.answer(request, slug)

    @extend_schema(
        operation_id="countExtraBeds",
        summary="How many extra beds are made up and warm",
        request=CountExtraBedsSerializer,
        responses={200: ExtraBedsSerializer},
        tags=["cold nights"],
    )
    def put(self, request: Request, slug: str) -> Response:
        site, body = self.site(request, slug), _read(CountExtraBedsSerializer, request)
        self.need_plan(site)
        with rls.system():
            beds.count_extra_beds(actor_of(request), site, body["ready"])
        return self.answer(request, slug)

    @extend_schema(
        operation_id="closeExtraBeds",
        summary="No new guest gets an extra bed. Whoever sleeps there stays",
        responses={200: ExtraBedsSerializer},
        tags=["cold nights"],
    )
    def delete(self, request: Request, slug: str) -> Response:
        with rls.system():
            beds.close_extra_beds(self.site(request, slug), actor_of(request))
        return self.answer(request, slug)


class ShowExtraBedsView(_ExtraBeds):
    @extend_schema(
        operation_id="showExtraBeds",
        summary="Put the extra beds on the bed board, so that staff can hold them",
        request=None,
        responses={200: ExtraBedsSerializer},
        tags=["cold nights"],
    )
    def post(self, request: Request, slug: str) -> Response:
        site = self.site(request, slug)
        self.need_plan(site)
        with rls.system():
            beds.show_extra_beds(actor_of(request), site)
        return self.answer(request, slug)
