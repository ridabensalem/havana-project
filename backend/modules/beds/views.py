from typing import Any
from uuid import UUID

from django.http import Http404
from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response

from modules.access.api import HasRole, StaffView, actor_of
from modules.beds import selectors, services
from modules.beds.models import Allocation, Kind
from modules.beds.selectors import BED_ROLES
from modules.beds.serializers import (
    AllocationSerializer,
    BoardSerializer,
    CheckInSerializer,
    HoldSerializer,
    MoveSerializer,
    read,
)
from modules.core.idempotency import KEY_HEADER, once


def shown(allocation: Allocation) -> dict[str, Any]:
    return dict(AllocationSerializer(allocation).data)


class BedView(StaffView):
    policy = HasRole(*BED_ROLES)


class BoardView(BedView):
    @extend_schema(
        operation_id="board",
        summary="Every bed of one shelter, who is in it and who is waiting",
        responses={200: BoardSerializer},
        tags=["beds"],
    )
    def get(self, request: Request, slug: str) -> Response:
        actor = actor_of(request)
        site = actor.site(slug, *BED_ROLES)
        if site is None:
            raise Http404
        services.note_board_view(actor, site)
        return Response(BoardSerializer(selectors.board(site)).data)


class HoldsView(BedView):
    @extend_schema(
        operation_id="holdBed",
        summary="Hold a bed for 15 minutes",
        parameters=[KEY_HEADER],
        request=HoldSerializer,
        responses={201: AllocationSerializer},
        tags=["beds"],
    )
    def post(self, request: Request) -> Response:
        body = read(HoldSerializer, request.data)
        return once(
            request,
            lambda: shown(
                services.hold(
                    actor_of(request),
                    bed_id=body["bed"],
                    guest_id=body.get("guest"),
                    household_id=body.get("household"),
                )
            ),
        )


class HoldView(BedView):
    @extend_schema(
        operation_id="releaseBed",
        summary="Release a held bed",
        responses={204: None},
        tags=["beds"],
    )
    def delete(self, request: Request, allocation_id: UUID) -> Response:
        services.release(actor_of(request), allocation_id)
        return Response(status=204)


class _MoveView(BedView):
    kind: Kind

    def move(self, request: Request, allocation_id: UUID) -> Response:
        body = read(MoveSerializer, request.data)
        actor = actor_of(request)
        return once(
            request,
            lambda: shown(services.move(actor, self.kind, allocation_id, bed_id=body["bed"])),
        )


class MoveHoldView(_MoveView):
    kind = Kind.HOLD

    @extend_schema(
        operation_id="moveHold",
        summary="Hold another bed instead, for a new 15 minutes",
        parameters=[KEY_HEADER],
        request=MoveSerializer,
        responses={201: AllocationSerializer},
        tags=["beds"],
    )
    def post(self, request: Request, allocation_id: UUID) -> Response:
        return self.move(request, allocation_id)


class MoveStayView(_MoveView):
    kind = Kind.STAY

    @extend_schema(
        operation_id="moveStay",
        summary="Move a guest to another bed. The old one goes to cleaning",
        parameters=[KEY_HEADER],
        request=MoveSerializer,
        responses={201: AllocationSerializer},
        tags=["beds"],
    )
    def post(self, request: Request, allocation_id: UUID) -> Response:
        return self.move(request, allocation_id)


class ReadyView(BedView):
    @extend_schema(
        operation_id="markBedReady",
        summary="The bedding is changed",
        request=None,
        responses={204: None},
        tags=["beds"],
    )
    def post(self, request: Request, bed_id: UUID) -> Response:
        services.mark_ready(actor_of(request), bed_id)
        return Response(status=204)


class StaysView(BedView):
    @extend_schema(
        operation_id="checkIn",
        summary="Check in the guest of a held bed",
        parameters=[KEY_HEADER],
        request=CheckInSerializer,
        responses={201: AllocationSerializer},
        tags=["beds"],
    )
    def post(self, request: Request) -> Response:
        body = read(CheckInSerializer, request.data)
        return once(request, lambda: shown(services.check_in(actor_of(request), body["hold"])))


class CheckOutView(BedView):
    @extend_schema(
        operation_id="checkOut",
        summary="End a stay. The bed goes to cleaning",
        request=None,
        responses={200: AllocationSerializer},
        tags=["beds"],
    )
    def post(self, request: Request, allocation_id: UUID) -> Response:
        return Response(shown(services.check_out(actor_of(request), allocation_id)))
