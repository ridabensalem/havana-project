from typing import Any
from uuid import UUID

from django.http import Http404
from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response

from modules.access.api import HasRole, Role, SiteName, StaffView, actor_of
from modules.core.idempotency import KEY_HEADER, once
from modules.core.policies import Public
from modules.core.visitors import VisitorForms, VisitorLookups, VisitorView
from modules.volunteers import selectors, services
from modules.volunteers.serializers import (
    AskForShiftSerializer,
    GiveBackSerializer,
    LinkKeySerializer,
    LinkSentSerializer,
    MyShiftsSerializer,
    NewLinkSerializer,
    Plain,
    PublicShiftSerializer,
    PublicShiftsSerializer,
    PublishShiftSerializer,
    ShiftCancelledSerializer,
    ShiftPublishedSerializer,
    SiteShiftsSerializer,
)


def read(serializer: type[Plain], request: Request) -> dict[str, Any]:
    form = serializer(data=request.data)
    form.is_valid(raise_exception=True)
    valid: dict[str, Any] = form.validated_data
    return valid


class PublicShiftsView(VisitorView):
    policy = Public("Shifts are for everyone. Protected shelters are left out.")

    @extend_schema(
        operation_id="publicShifts",
        summary="Shifts that still need people",
        responses={200: PublicShiftsSerializer},
        tags=["public"],
    )
    def get(self, request: Request) -> Response:
        shifts = selectors.public_shifts(with_places=True)
        return Response(PublicShiftsSerializer({"shifts": shifts}).data)


class PublicShiftView(VisitorView):
    policy = Public("A shift is for everyone. Protected shelters are left out.")

    @extend_schema(
        operation_id="publicShift",
        summary="One shift, also if it has enough people",
        responses={200: PublicShiftSerializer},
        tags=["public"],
    )
    def get(self, request: Request, code: str) -> Response:
        return Response(PublicShiftSerializer(selectors.public_shift(code)).data)


class SignupsView(VisitorView):
    policy = Public("Volunteers have no account. Nothing is theirs before they press the link.")
    throttle_classes = (VisitorForms,)

    @extend_schema(
        operation_id="askForShift",
        summary="Get a link by email that takes this shift",
        request=AskForShiftSerializer,
        responses={201: LinkSentSerializer},
        tags=["public"],
    )
    def post(self, request: Request) -> Response:
        sent = services.ask_for_shift(read(AskForShiftSerializer, request))
        return Response(LinkSentSerializer(sent).data, status=201)


class MyShiftsView(VisitorView):
    policy = Public("The key from the email is the proof.")
    throttle_classes = (VisitorLookups,)

    @extend_schema(
        operation_id="myShifts",
        summary="Open the link from the email. The first time, this takes the shift",
        request=LinkKeySerializer,
        responses={200: MyShiftsSerializer},
        tags=["public"],
    )
    def post(self, request: Request) -> Response:
        found = services.open_link(read(LinkKeySerializer, request)["key"])
        return Response(MyShiftsSerializer(found).data)


class GiveBackView(VisitorView):
    policy = Public("The key from the email is the proof.")
    throttle_classes = (VisitorLookups,)

    @extend_schema(
        operation_id="giveShiftBack",
        summary="I cannot come",
        request=GiveBackSerializer,
        responses={200: MyShiftsSerializer},
        tags=["public"],
    )
    def post(self, request: Request) -> Response:
        body = read(GiveBackSerializer, request)
        return Response(MyShiftsSerializer(services.give_back(body["key"], body["shift"])).data)


class NewLinkView(VisitorView):
    policy = Public("The answer is the same for an address that we do not know.")
    throttle_classes = (VisitorForms,)

    @extend_schema(
        operation_id="askForLink",
        summary="Get a new link to the own shifts by email",
        request=NewLinkSerializer,
        responses={201: LinkSentSerializer},
        tags=["public"],
    )
    def post(self, request: Request) -> Response:
        sent = services.ask_for_link(read(NewLinkSerializer, request)["email"])
        return Response(LinkSentSerializer(sent).data, status=201)


class ManagerView(StaffView):
    policy = HasRole(Role.SHELTER_MANAGER)

    def site(self, request: Request, slug: str) -> SiteName:
        site = actor_of(request).site(slug, Role.SHELTER_MANAGER)
        if site is None:
            raise Http404
        return site


class SiteShiftsView(ManagerView):
    @extend_schema(
        operation_id="siteShifts",
        summary="Coming shifts and who comes",
        responses={200: SiteShiftsSerializer},
        tags=["volunteers"],
    )
    def get(self, request: Request, slug: str) -> Response:
        found = selectors.site_shifts(self.site(request, slug))
        return Response(SiteShiftsSerializer(found).data)

    @extend_schema(
        operation_id="publishShift",
        summary="Put a shift on the public site",
        parameters=[KEY_HEADER],
        request=PublishShiftSerializer,
        responses={201: ShiftPublishedSerializer},
        tags=["volunteers"],
    )
    def post(self, request: Request, slug: str) -> Response:
        site = self.site(request, slug)
        body = read(PublishShiftSerializer, request)

        def work() -> dict[str, Any]:
            shift = services.publish(actor_of(request), site, body)
            return dict(ShiftPublishedSerializer(shift).data)

        return once(request, work)


class CancelShiftView(ManagerView):
    @extend_schema(
        operation_id="cancelShift",
        summary="Cancel a shift. The answer says who must hear it",
        request=None,
        parameters=[KEY_HEADER],
        responses={200: ShiftCancelledSerializer},
        tags=["volunteers"],
    )
    def post(self, request: Request, shift_id: UUID) -> Response:
        sites = actor_of(request).site_ids(Role.SHELTER_MANAGER)
        return once(
            request,
            lambda: dict(ShiftCancelledSerializer(services.cancel(sites, shift_id)).data),
            status=200,
        )


class SkillSeenView(ManagerView):
    @extend_schema(
        operation_id="sawSkill",
        summary="The manager saw the certificate or the licence",
        request=None,
        responses={204: None},
        tags=["volunteers"],
    )
    def post(self, request: Request, signup_id: UUID) -> Response:
        actor = actor_of(request)
        services.see_skill(actor, actor.site_ids(Role.SHELTER_MANAGER), signup_id)
        return Response(status=204)
