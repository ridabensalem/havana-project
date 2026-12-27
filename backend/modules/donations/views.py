from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response

from modules.core.idempotency import KEY_HEADER
from modules.core.policies import Public
from modules.core.visitors import VisitorForms, VisitorLookups, VisitorView
from modules.donations import selectors, services
from modules.donations.serializers import (
    GiveMoneySerializer,
    GivenSerializer,
    MakePromiseSerializer,
    NeedsSerializer,
    PromisedSerializer,
    ReceiptSerializer,
)


class NeedsView(VisitorView):
    policy = Public("What the shelters need, all together. It does not say which shelter.")

    @extend_schema(
        operation_id="publicNeeds",
        summary="What runs low, and what others promised",
        responses={200: NeedsSerializer},
        tags=["public"],
    )
    def get(self, request: Request) -> Response:
        return Response(NeedsSerializer({"needs": selectors.needs()}).data)


class PledgesView(VisitorView):
    policy = Public("Anyone may promise something. We ask for no name.")
    throttle_classes = (VisitorForms,)

    @extend_schema(
        operation_id="promise",
        summary="Promise to bring something within seven days",
        parameters=[KEY_HEADER],
        request=MakePromiseSerializer,
        responses={201: PromisedSerializer},
        tags=["public"],
    )
    def post(self, request: Request) -> Response:
        form = MakePromiseSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        key = request.headers.get("Idempotency-Key", "")
        made = services.promise(form.validated_data["need"], form.validated_data["amount"], key)
        return Response(PromisedSerializer(made).data, status=201)


class GiftsView(VisitorView):
    policy = Public("Anyone may give money. We ask for no name, and never for a card.")
    throttle_classes = (VisitorForms,)

    @extend_schema(
        operation_id="giveMoney",
        summary="Give money. In test mode no money moves",
        parameters=[KEY_HEADER],
        request=GiveMoneySerializer,
        responses={201: GivenSerializer},
        tags=["public"],
    )
    def post(self, request: Request) -> Response:
        form = GiveMoneySerializer(data=request.data)
        form.is_valid(raise_exception=True)
        key = request.headers.get("Idempotency-Key", "")
        given = services.give(form.validated_data["cents"], key)
        return Response(GivenSerializer(given).data, status=201)


class ReceiptView(VisitorView):
    policy = Public("The number on the receipt is enough. The answer names nobody.")
    throttle_classes = (VisitorLookups,)

    @extend_schema(
        operation_id="receipt",
        summary="What a gift paid for",
        responses={200: ReceiptSerializer},
        tags=["public"],
    )
    def get(self, request: Request, number: str) -> Response:
        return Response(ReceiptSerializer(selectors.receipt(number)).data)
