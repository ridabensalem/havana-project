from typing import Any

from rest_framework import serializers

STATES = [("ok", "ok"), ("error", "error")]


class HealthSerializer(serializers.Serializer[Any]):
    status = serializers.ChoiceField(choices=STATES)
    database = serializers.ChoiceField(choices=STATES)
    redis = serializers.ChoiceField(choices=STATES)


class SettingsSerializer(serializers.Serializer[Any]):
    demo = serializers.BooleanField()
