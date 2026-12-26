from typing import Any

from rest_framework import serializers

from modules.access.codes import code
from modules.access.models import AuditEvent, Role


class SiteNameSerializer(serializers.Serializer[Any]):
    slug = serializers.CharField()
    name = serializers.CharField()


class HeldRoleSerializer(serializers.Serializer[Any]):
    role = serializers.ChoiceField(choices=Role.choices)
    organisation_wide = serializers.BooleanField()
    sites = SiteNameSerializer(many=True)


class MeSerializer(serializers.Serializer[Any]):
    name = serializers.CharField()
    roles = HeldRoleSerializer(many=True)
    shared_computer = serializers.BooleanField()


class SessionSerializer(serializers.Serializer[Any]):
    shared_computer = serializers.BooleanField()


class DemoLoginSerializer(serializers.Serializer[Any]):
    persona = serializers.CharField(max_length=30)


class FirstPageSerializer(serializers.Serializer[Any]):
    lands_on = serializers.CharField()


class AuditEventSerializer(serializers.ModelSerializer[AuditEvent]):
    """No id leads from here to a guest. The code is only for comparing lines."""

    staff = serializers.CharField(source="staff.name", default=None, allow_null=True)
    about = serializers.CharField(source="about.name", default=None, allow_null=True)
    site = serializers.CharField(source="site.name", default=None, allow_null=True)
    guest = serializers.SerializerMethodField()

    class Meta:
        model = AuditEvent
        fields = ("id", "at", "action", "staff", "about", "site", "guest", "reason")

    def get_guest(self, event: AuditEvent) -> str | None:
        if event.guest_id:
            return code("G", event.guest_id)
        return code("F", event.household_id) if event.household_id else None


class AuditQuerySerializer(serializers.Serializer[Any]):
    """The filters. Days are days at the first shelter of the organisation."""

    action = serializers.CharField(required=False, max_length=60)
    site = serializers.CharField(required=False, max_length=50)
    staff = serializers.UUIDField(required=False)
    since = serializers.DateField(required=False)
    until = serializers.DateField(required=False)


class AuditStaffSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    name = serializers.CharField()


class AuditFiltersSerializer(serializers.Serializer[Any]):
    now = serializers.DateTimeField()
    timezone = serializers.CharField()
    actions = serializers.ListField(child=serializers.CharField())
    sites = SiteNameSerializer(many=True)
    staff = AuditStaffSerializer(many=True)
