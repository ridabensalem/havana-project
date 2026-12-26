from datetime import date
from typing import Any
from uuid import UUID

from django.http import Http404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import ValidationError

from modules.access.api import HasRole, Role, SiteName, StaffView, actor_of
from modules.core.idempotency import KEY_HEADER, once
from modules.kitchen import selectors, services
from modules.kitchen.serializers import (
    CountedSerializer,
    CountStockSerializer,
    DayPlannedSerializer,
    DeliveredSerializer,
    DeliveriesQuerySerializer,
    DeliveriesSerializer,
    KitchenSerializer,
    Plain,
    PlanDaySerializer,
    RecordDeliverySerializer,
)

KITCHEN_ROLES = (Role.KITCHEN_LEAD, Role.SHELTER_MANAGER)


def read(serializer: type[Plain], data: Any) -> dict[str, Any]:
    form = serializer(data=data)
    form.is_valid(raise_exception=True)
    valid: dict[str, Any] = form.validated_data
    return valid


class KitchenRolesView(StaffView):
    policy = HasRole(*KITCHEN_ROLES)

    def site(self, request: Request, slug: str) -> SiteName:
        site = actor_of(request).site(slug, *KITCHEN_ROLES)
        if site is None:
            raise Http404
        return site


class KitchenView(KitchenRolesView):
    @extend_schema(
        operation_id="kitchen",
        summary="Portions, food needs as numbers, stock and the week",
        responses={200: KitchenSerializer},
        tags=["kitchen"],
    )
    def get(self, request: Request, slug: str) -> Response:
        return Response(KitchenSerializer(selectors.kitchen(self.site(request, slug))).data)


class MealPlanView(KitchenRolesView):
    @extend_schema(
        operation_id="planDay",
        summary="Change who cooks, what there is, when, or the spare portions. Send only changes",
        parameters=[OpenApiParameter("day", OpenApiTypes.DATE, OpenApiParameter.PATH)],
        request=PlanDaySerializer,
        responses={200: DayPlannedSerializer},
        tags=["kitchen"],
    )
    def patch(self, request: Request, slug: str, day: date) -> Response:
        site = self.site(request, slug)
        plan = services.plan_day(site, day, read(PlanDaySerializer, request.data))
        return Response(DayPlannedSerializer(plan).data)


class DeliveriesView(KitchenRolesView):
    @extend_schema(
        operation_id="deliveries",
        summary="What arrived in the last week, or everything",
        parameters=[DeliveriesQuerySerializer],
        responses={200: DeliveriesSerializer},
        tags=["kitchen"],
    )
    def get(self, request: Request, slug: str) -> Response:
        site = self.site(request, slug)
        query = read(DeliveriesQuerySerializer, request.query_params)
        found = selectors.deliveries(site, all_of_them=query["all"])
        return Response(DeliveriesSerializer(found).data)

    @extend_schema(
        operation_id="recordDelivery",
        summary="Add a delivery to the stock. Without a batch number it gets one of ours",
        parameters=[KEY_HEADER],
        request=RecordDeliverySerializer,
        responses={201: DeliveredSerializer},
        tags=["kitchen"],
    )
    def post(self, request: Request, slug: str) -> Response:
        site = self.site(request, slug)
        body = read(RecordDeliverySerializer, request.data)
        if body["use_by"] and body["use_by"] < selectors.today(site):
            raise ValidationError({"use_by": ["This date has passed."]})

        def work() -> dict[str, Any]:
            line = services.deliver(actor_of(request), site, body)
            shown = {"id": line.pk, "batch": line.batch_id, "code": line.batch.code}
            return dict(DeliveredSerializer(shown).data)

        return once(request, work)


class TakeBackView(KitchenRolesView):
    @extend_schema(
        operation_id="takeBackDelivery",
        summary="This delivery was wrong. It stays on the list, crossed out",
        request=None,
        responses={204: None},
        tags=["kitchen"],
    )
    def post(self, request: Request, delivery_id: UUID) -> Response:
        actor = actor_of(request)
        services.take_back(actor, actor.site_ids(*KITCHEN_ROLES), delivery_id)
        return Response(status=204)


class StockCountsView(KitchenRolesView):
    @extend_schema(
        operation_id="countStock",
        summary="Save what is on the shelf. Each difference adds a line with a reason",
        parameters=[KEY_HEADER],
        request=CountStockSerializer,
        responses={201: CountedSerializer},
        tags=["kitchen"],
    )
    def post(self, request: Request, slug: str) -> Response:
        site = self.site(request, slug)
        body = read(CountStockSerializer, request.data)
        return once(request, lambda: dict(services.count(actor_of(request), site, body["counts"])))
