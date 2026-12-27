"""Gifts, for the manager of a shelter."""

from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response

from modules.access.api import HasRole, Role, SiteName, StaffView, actor_of
from modules.core.idempotency import KEY_HEADER, once
from modules.donations import selectors, services
from modules.donations.staff_serializers import (
    BoughtSerializer,
    BroughtSerializer,
    DonationsSerializer,
    PurchaseSerializer,
    ReceiptNumberSerializer,
)


def _site(request: Request) -> SiteName:
    """The first shelter that this manager runs."""
    held = actor_of(request).held
    return next(site for role in held if role.role == Role.SHELTER_MANAGER for site in role.sites)


class DonationsView(StaffView):
    policy = HasRole(Role.SHELTER_MANAGER)

    @extend_schema(
        operation_id="donations",
        summary="The last gifts, what is left of them, and what is promised",
        responses={200: DonationsSerializer},
        tags=["donations"],
    )
    def get(self, request: Request) -> Response:
        return Response(DonationsSerializer(selectors.overview(_site(request))).data)


class PurchasesView(StaffView):
    policy = HasRole(Role.SHELTER_MANAGER)

    @extend_schema(
        operation_id="useGifts",
        summary="Write down what gifts paid for. The oldest gift is used first",
        parameters=[KEY_HEADER],
        request=PurchaseSerializer,
        responses={201: BoughtSerializer},
        tags=["donations"],
    )
    def post(self, request: Request) -> Response:
        form = PurchaseSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        body, actor = form.validated_data, actor_of(request)
        return once(
            request,
            lambda: {
                "id": str(services.bought(actor, _site(request), body["what"], body["cents"]).pk)
            },
        )


class GoodsView(StaffView):
    policy = HasRole(Role.SHELTER_MANAGER)

    @extend_schema(
        operation_id="goodsBrought",
        summary="Someone brought something. The answer is the number of their receipt",
        parameters=[KEY_HEADER],
        request=BroughtSerializer,
        responses={201: ReceiptNumberSerializer},
        tags=["donations"],
    )
    def post(self, request: Request) -> Response:
        form = BroughtSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        actor = actor_of(request)
        return once(
            request,
            lambda: {"number": services.brought(actor, _site(request), form.validated_data).number},
        )
