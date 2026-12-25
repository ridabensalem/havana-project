from typing import Any

from rest_framework import serializers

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
    staff = serializers.CharField(source="staff.name", default=None, allow_null=True)
    site = serializers.CharField(source="site.slug", default=None, allow_null=True)

    class Meta:
        model = AuditEvent
        fields = ("id", "at", "action", "staff", "site", "guest_id", "household_id", "reason")
