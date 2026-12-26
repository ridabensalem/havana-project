"""Staff, roles and lost phones, for an organisation admin."""

from typing import Any
from uuid import UUID
from zoneinfo import available_timezones

from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from modules.access import accounts
from modules.access.models import Role
from modules.access.policies import HasRole, actor_of
from modules.access.serializers import SiteNameSerializer
from modules.access.staff_view import StaffView
from modules.core.idempotency import KEY_HEADER, once

Plain = serializers.Serializer[Any]
GIVEN_BY_ADMINS = [choice for choice in Role.choices if choice[0] != Role.VOLUNTEER]


class RoleRowSerializer(Plain):
    id = serializers.UUIDField()
    role = serializers.ChoiceField(choices=Role.choices)
    site = serializers.CharField(allow_null=True)
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField(allow_null=True)


class PersonRowSerializer(Plain):
    id = serializers.UUIDField()
    name = serializers.CharField()
    email = serializers.CharField()
    ended_at = serializers.DateTimeField(allow_null=True)
    roles = RoleRowSerializer(many=True)


class PeopleSerializer(Plain):
    now = serializers.DateTimeField()
    timezone = serializers.CharField()
    sites = SiteNameSerializer(many=True)
    people = PersonRowSerializer(many=True)


class AccountChangeSerializer(Plain):
    action = serializers.CharField()
    by = serializers.CharField(allow_null=True)
    at = serializers.DateTimeField()


class StaffPersonSerializer(PersonRowSerializer):
    now = serializers.DateTimeField()
    timezone = serializers.CharField()
    sites = SiteNameSerializer(many=True)
    is_you = serializers.BooleanField()
    has_phone = serializers.BooleanField()
    changes = AccountChangeSerializer(many=True)


class GiveRoleSerializer(Plain):
    role = serializers.ChoiceField(choices=GIVEN_BY_ADMINS)
    site = serializers.CharField(max_length=50, allow_null=True)
    until = serializers.DateField(allow_null=True)


class AddPersonSerializer(GiveRoleSerializer):
    name = serializers.CharField(max_length=120)
    email = serializers.EmailField(max_length=254)


class FirstPasswordSerializer(Plain):
    id = serializers.UUIDField()
    name = serializers.CharField()
    first_password = serializers.CharField()


class RemovePhoneSerializer(Plain):
    how = serializers.CharField(max_length=300)


class PhoneNoticeSerializer(Plain):
    id = serializers.UUIDField()
    name = serializers.CharField()
    by = serializers.CharField()
    how = serializers.CharField()
    at = serializers.DateTimeField()


class PhoneNoticesSerializer(Plain):
    notices = PhoneNoticeSerializer(many=True)


def read(serializer: type[Plain], request: Request) -> dict[str, Any]:
    form = serializer(data=request.data)
    form.is_valid(raise_exception=True)
    valid: dict[str, Any] = form.validated_data
    return valid


class AdminView(StaffView):
    policy = HasRole(Role.ORGANISATION_ADMIN)


class PeopleView(AdminView):
    @extend_schema(
        operation_id="people",
        summary="Everyone with an account in the organisation",
        responses={200: PeopleSerializer},
        tags=["admin"],
    )
    def get(self, request: Request) -> Response:
        return Response(PeopleSerializer(accounts.people(actor_of(request))).data)

    @extend_schema(
        operation_id="addPerson",
        summary="Make an account with a first password, which is shown only here",
        parameters=[KEY_HEADER],
        request=AddPersonSerializer,
        responses={201: FirstPasswordSerializer},
        tags=["admin"],
    )
    def post(self, request: Request) -> Response:
        body = read(AddPersonSerializer, request)
        key = request.headers.get("Idempotency-Key", "")
        made = accounts.add_person(actor_of(request), body, key)
        return Response(FirstPasswordSerializer(made).data, status=201)


class PersonView(AdminView):
    @extend_schema(
        operation_id="person",
        summary="One person, their roles and the last changes",
        responses={200: StaffPersonSerializer},
        tags=["admin"],
    )
    def get(self, request: Request, staff_id: UUID) -> Response:
        return Response(StaffPersonSerializer(accounts.person(actor_of(request), staff_id)).data)


class GiveRoleView(AdminView):
    @extend_schema(
        operation_id="giveRole",
        summary="Give someone another role",
        parameters=[KEY_HEADER],
        request=GiveRoleSerializer,
        responses={201: None},
        tags=["admin"],
    )
    def post(self, request: Request, staff_id: UUID) -> Response:
        body = read(GiveRoleSerializer, request)

        def give() -> dict[str, Any]:
            accounts.give_role(actor_of(request), staff_id, body)
            return {}

        return once(request, give)


class EndRoleView(AdminView):
    @extend_schema(
        operation_id="endRole",
        summary="End a role now",
        request=None,
        responses={204: None},
        tags=["admin"],
    )
    def post(self, request: Request, role_id: UUID) -> Response:
        accounts.end_role(actor_of(request), role_id)
        return Response(status=204)


class RemovePhoneView(AdminView):
    @extend_schema(
        operation_id="removePhone",
        summary="Remove a lost phone and give a new first password",
        request=RemovePhoneSerializer,
        responses={200: FirstPasswordSerializer},
        tags=["admin"],
    )
    def post(self, request: Request, staff_id: UUID) -> Response:
        how = read(RemovePhoneSerializer, request)["how"]
        done = accounts.remove_phone(actor_of(request), staff_id, how)
        return Response(FirstPasswordSerializer(done).data)


class EndAccountView(AdminView):
    @extend_schema(
        operation_id="endAccount",
        summary="End an account and sign the person out",
        request=None,
        responses={204: None},
        tags=["admin"],
    )
    def post(self, request: Request, staff_id: UUID) -> Response:
        accounts.end_account(actor_of(request), staff_id)
        return Response(status=204)


class PhoneNoticesView(StaffView):
    policy = HasRole(Role.SHELTER_MANAGER)

    @extend_schema(
        operation_id="phoneNotices",
        summary="Phones that an admin removed, for the manager of the shelter",
        responses={200: PhoneNoticesSerializer},
        tags=["admin"],
    )
    def get(self, request: Request) -> Response:
        notices = accounts.phone_notices(actor_of(request))
        return Response(PhoneNoticesSerializer({"notices": notices}).data)


class PhoneNoticeSeenView(StaffView):
    policy = HasRole(Role.SHELTER_MANAGER)

    @extend_schema(
        operation_id="sawPhoneNotice",
        summary="Take a notice off the page",
        request=None,
        responses={204: None},
        tags=["admin"],
    )
    def post(self, request: Request, notice_id: UUID) -> Response:
        accounts.saw_phone_notice(actor_of(request), notice_id)
        return Response(status=204)


class TimeZoneField(serializers.CharField):
    def to_internal_value(self, data: Any) -> str:
        text = super().to_internal_value(data)
        if text not in available_timezones():
            raise serializers.ValidationError("There is no such time zone.")
        return text
