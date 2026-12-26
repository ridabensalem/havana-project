from collections.abc import Iterable
from typing import Any
from uuid import UUID

from asgiref.sync import sync_to_async
from django.db import connection
from django.http import Http404, HttpRequest, StreamingHttpResponse
from django.http.response import HttpResponseBase
from django.views import View
from drf_spectacular.utils import extend_schema
from rest_framework.negotiation import DefaultContentNegotiation
from rest_framework.renderers import BaseRenderer
from rest_framework.request import Request
from rest_framework.response import Response

from modules.access.api import Actor, HasRole, StaffView, actor_of
from modules.beds import selectors, services
from modules.beds.models import Allocation, Kind
from modules.beds.selectors import BED_ROLES
from modules.beds.serializers import (
    AllocationSerializer,
    BoardSerializer,
    CheckInSerializer,
    CheckOutSerializer,
    HoldSerializer,
    MoveSerializer,
    read,
)
from modules.core import live
from modules.core.idempotency import KEY_HEADER, once


def shown(allocation: Allocation) -> dict[str, Any]:
    return dict(AllocationSerializer(allocation).data)


def chosen(actor: Actor, allocation: Allocation, body: dict[str, Any]) -> dict[str, Any]:
    services.note_choice(
        actor,
        allocation.bed_id,
        allocation,
        first=body.get("first_suggestion"),
        why=body["why_not_first"].strip(),
    )
    return shown(allocation)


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
        services.note_view(actor, site, "board")
        return Response(BoardSerializer(selectors.board(site)).data)


class _AnyAccept(DefaultContentNegotiation):
    """A browser asks for an event stream, and gets errors as JSON all the same."""

    def select_renderer(
        self, request: Request, renderers: Iterable[BaseRenderer], format_suffix: str | None = None
    ) -> tuple[BaseRenderer, str]:
        first = next(iter(renderers))
        return first, first.media_type or ""


class _MayFollowView(BedView):
    """The same checks and error answers as every other endpoint. Answers with the site id."""

    schema = None
    content_negotiation_class = _AnyAccept

    def get(self, request: Request) -> Response:
        site = actor_of(request).site(request.query_params.get("site", ""), *BED_ROLES)
        if site is None:
            raise Http404
        return Response(site.id)


def _may_follow(request: HttpRequest) -> HttpResponseBase:
    answer = _MayFollowView.as_view()(request)
    if isinstance(answer, Response):
        answer.render()
    # The stream stays open for minutes. It must not keep a database connection that long.
    if not connection.in_atomic_block:
        connection.close()
    return answer


class LiveView(View):
    """Server-sent events: `beds_changed`, and nothing about guests. See modules/core/live.py.

    Not in the API description, because a generated client cannot follow a stream.
    """

    policy = HasRole(*BED_ROLES)

    async def get(self, request: HttpRequest) -> HttpResponseBase:
        answer = await sync_to_async(_may_follow)(request)
        if not isinstance(answer, Response) or answer.status_code != 200:
            return answer
        parts = live.stream(answer.data, request.GET["site"])
        headers = {"Cache-Control": "no-store"}
        return StreamingHttpResponse(parts, content_type="text/event-stream", headers=headers)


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
        actor = actor_of(request)

        def work() -> dict[str, Any]:
            held = services.hold(
                actor,
                bed_id=body["bed"],
                guest_id=body.get("guest"),
                household_id=body.get("household"),
            )
            return chosen(actor, held, body)

        return once(request, work)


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
            lambda: chosen(
                actor, services.move(actor, self.kind, allocation_id, bed_id=body["bed"]), body
            ),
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
        request=CheckOutSerializer,
        responses={200: AllocationSerializer},
        tags=["beds"],
    )
    def post(self, request: Request, allocation_id: UUID) -> Response:
        body = read(CheckOutSerializer, request.data)
        stay = services.check_out(actor_of(request), allocation_id, destination=body["destination"])
        return Response(shown(stay))
