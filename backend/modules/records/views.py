from typing import Any
from uuid import UUID

from django.http import Http404
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from modules.access.api import AdminView, HasRole, Role, SiteName, StaffView, actor_of
from modules.records import asking, keeping
from modules.records.serializers import (
    DeleteGuestSerializer,
    FindGuestSerializer,
    FoundGuestsSerializer,
    GuestCopySerializer,
    KeepingFormSerializer,
    KeepingSerializer,
)


def read(serializer: type[serializers.Serializer[Any]], request: Request) -> dict[str, Any]:
    form = serializer(data=request.data)
    form.is_valid(raise_exception=True)
    valid: dict[str, Any] = form.validated_data
    return valid


class KeepingView(AdminView):
    @extend_schema(
        operation_id="keeping",
        summary="How long records are kept, and what the next clean-up deletes",
        responses={200: KeepingSerializer},
        tags=["admin"],
    )
    def get(self, request: Request) -> Response:
        return Response(KeepingSerializer(keeping.page(actor_of(request))).data)

    @extend_schema(
        operation_id="saveKeeping",
        summary="Change how many months records are kept",
        request=KeepingFormSerializer,
        responses={200: KeepingSerializer},
        tags=["admin"],
    )
    def put(self, request: Request) -> Response:
        keeping.save(actor_of(request), read(KeepingFormSerializer, request))
        return self.get(request)


class GuestDataView(StaffView):
    policy = HasRole(Role.SHELTER_MANAGER)

    def site(self, request: Request, slug: str) -> SiteName:
        site = actor_of(request).site(slug, Role.SHELTER_MANAGER)
        if site is None:
            raise Http404
        return site


class FindGuestView(GuestDataView):
    @extend_schema(
        operation_id="findGuest",
        summary="Find a guest by name. A name never goes into an address, so this is a POST",
        request=FindGuestSerializer,
        responses={200: FoundGuestsSerializer},
        tags=["guest data"],
    )
    def post(self, request: Request, slug: str) -> Response:
        text = read(FindGuestSerializer, request)["text"]
        found = asking.find(self.site(request, slug), text)
        return Response(FoundGuestsSerializer(found).data)


class CopyGuestView(GuestDataView):
    @extend_schema(
        operation_id="copyGuestData",
        summary="Everything this shelter may know about a guest, for that guest. It is recorded",
        request=None,
        responses={200: GuestCopySerializer},
        tags=["guest data"],
    )
    def post(self, request: Request, slug: str, who_id: UUID) -> Response:
        made = asking.copy(actor_of(request), self.site(request, slug), who_id)
        return Response(GuestCopySerializer(made).data)


class DeleteGuestView(GuestDataView):
    @extend_schema(
        operation_id="deleteGuest",
        summary="Delete everything about a guest who asked for it",
        request=DeleteGuestSerializer,
        responses={204: None},
        tags=["guest data"],
    )
    def post(self, request: Request, slug: str, who_id: UUID) -> Response:
        typed = read(DeleteGuestSerializer, request)["name"]
        asking.delete(actor_of(request), self.site(request, slug), who_id, typed)
        return Response(status=204)
