from typing import Any

from rest_framework import serializers

from modules.outreach.models import ColdPlan


class ColdPlanSerializer(serializers.ModelSerializer[ColdPlan]):
    lowest_temperature = serializers.FloatField()

    class Meta:
        model = ColdPlan
        fields = ("opened_at", "lowest_temperature", "lowest_at")


class CurrentPlanSerializer(serializers.Serializer[Any]):
    plan = ColdPlanSerializer(allow_null=True)
