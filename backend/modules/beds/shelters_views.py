"""Shelters, rooms and beds, for an organisation admin."""

from typing import Any
from uuid import UUID

from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from modules.access.api import AdminView, TimeZoneField, actor_of
from modules.beds import shelters
from modules.beds.models import ROOMS_THAT_SUIT, ClosedReason
from modules.beds.serializers import read
from modules.core.idempotency import KEY_HEADER, once

Plain = serializers.Serializer[Any]


class ShelterRowSerializer(Plain):
    slug = serializers.CharField()
    name = serializers.CharField()
    protected = serializers.BooleanField()
    rooms = serializers.IntegerField()
    beds = serializers.IntegerField()
    closed = serializers.IntegerField()


class SheltersSerializer(Plain):
    now = serializers.DateTimeField()
    timezone = serializers.CharField()
    shelters = ShelterRowSerializer(many=True)


class ShelterBedSerializer(Plain):
    id = serializers.UUIDField()
    label = serializers.CharField()  # type: ignore[assignment]
    closed_reason = serializers.ChoiceField(choices=ClosedReason.choices, allow_null=True)


class ShelterRoomSerializer(Plain):
    id = serializers.UUIDField()
    name = serializers.CharField()
    kind = serializers.ChoiceField(choices=ROOMS_THAT_SUIT)
    beds = ShelterBedSerializer(many=True)
    next_label = serializers.CharField()


class ShelterSerializer(Plain):
    slug = serializers.CharField()
    name = serializers.CharField()
    protected = serializers.BooleanField()
    rooms = ShelterRoomSerializer(many=True)


class AddShelterSerializer(Plain):
    """There is no field for an address, on purpose."""

    name = serializers.CharField(max_length=80)
    protected = serializers.BooleanField()
    timezone = TimeZoneField(max_length=50, allow_null=True)
    minutes_by_van = serializers.IntegerField(min_value=0, max_value=600, allow_null=True)


class ShelterAddedSerializer(Plain):
    slug = serializers.CharField()


class AddRoomSerializer(Plain):
    name = serializers.CharField(max_length=60)
    kind = serializers.ChoiceField(choices=ROOMS_THAT_SUIT)
    beds = serializers.IntegerField(min_value=1, max_value=shelters.ROOM_AT_MOST)


class AddBedSerializer(Plain):
    label = serializers.CharField(max_length=20)  # type: ignore[assignment]


class MadeSerializer(Plain):
    id = serializers.UUIDField()


class CloseBedSerializer(Plain):
    reason = serializers.ChoiceField(choices=ClosedReason.choices)


class SheltersView(AdminView):
    @extend_schema(
        operation_id="shelters",
        summary="The shelters of the organisation. There is no address, because we store none",
        responses={200: SheltersSerializer},
        tags=["admin"],
    )
    def get(self, request: Request) -> Response:
        return Response(SheltersSerializer(shelters.shelters(actor_of(request))).data)

    @extend_schema(
        operation_id="addShelter",
        summary="Add a shelter",
        parameters=[KEY_HEADER],
        request=AddShelterSerializer,
        responses={201: ShelterAddedSerializer},
        tags=["admin"],
    )
    def post(self, request: Request) -> Response:
        body = read(AddShelterSerializer, request.data)
        return once(request, lambda: shelters.add_shelter(actor_of(request), body))


class ShelterView(AdminView):
    @extend_schema(
        operation_id="shelter",
        summary="Rooms and beds. It does not say whether a guest has a bed",
        responses={200: ShelterSerializer},
        tags=["admin"],
    )
    def get(self, request: Request, slug: str) -> Response:
        return Response(ShelterSerializer(shelters.shelter(actor_of(request), slug)).data)


class AddRoomView(AdminView):
    @extend_schema(
        operation_id="addRoom",
        summary="Add a room with beds",
        parameters=[KEY_HEADER],
        request=AddRoomSerializer,
        responses={201: MadeSerializer},
        tags=["admin"],
    )
    def post(self, request: Request, slug: str) -> Response:
        body = read(AddRoomSerializer, request.data)
        return once(request, lambda: shelters.add_room(actor_of(request), slug, body))


class AddBedView(AdminView):
    @extend_schema(
        operation_id="addBed",
        summary="Add a bed to a room",
        parameters=[KEY_HEADER],
        request=AddBedSerializer,
        responses={201: MadeSerializer},
        tags=["admin"],
    )
    def post(self, request: Request, room_id: UUID) -> Response:
        label = read(AddBedSerializer, request.data)["label"]
        return once(request, lambda: shelters.add_bed(actor_of(request), room_id, label))


class CloseBedView(AdminView):
    @extend_schema(
        operation_id="closeBed",
        summary="Nobody can get this bed. Refused while a guest has it",
        request=CloseBedSerializer,
        responses={204: None},
        tags=["admin"],
    )
    def post(self, request: Request, bed_id: UUID) -> Response:
        reason = read(CloseBedSerializer, request.data)["reason"]
        shelters.close_bed(actor_of(request), bed_id, reason)
        return Response(status=204)


class OpenBedView(AdminView):
    @extend_schema(
        operation_id="openBed",
        summary="Open a closed bed",
        request=None,
        responses={204: None},
        tags=["admin"],
    )
    def post(self, request: Request, bed_id: UUID) -> Response:
        shelters.open_bed(actor_of(request), bed_id)
        return Response(status=204)
