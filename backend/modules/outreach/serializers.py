from typing import Any

from rest_framework import serializers

from modules.outreach.models import ActionKind, ColdPlan, Gift


class ColdPlanSerializer(serializers.ModelSerializer[ColdPlan]):
    lowest_temperature = serializers.FloatField()

    class Meta:
        model = ColdPlan
        fields = ("opened_at", "lowest_temperature", "lowest_at")


class CurrentPlanSerializer(serializers.Serializer[Any]):
    plan = ColdPlanSerializer(allow_null=True)


Plain = serializers.Serializer[Any]

ACTIONS_AT_MOST = 50
RESULTS = ("applied", "already_applied", "conflict", "rejected")
PROBLEMS = ("name_missing", "place_missing", "too_long", "not_understood", "not_yours")
# The phone knows one more: waiting on the phone. The server can never give that answer.
REQUEST_STATUSES = ("not_wanted", "sent", "confirmed", "declined", "lapsed", "closed")


class ActionSerializer(Plain):
    id = serializers.UUIDField()
    kind = serializers.ChoiceField(choices=ActionKind.choices)
    number = serializers.IntegerField(min_value=0, max_value=2**31 - 1)
    at = serializers.DateTimeField()
    contact = serializers.UUIDField()


class AskAgainSerializer(ActionSerializer):
    pass


class ContactActionSerializer(ActionSerializer):
    """The whole record as the phone shows it. It has no place for a guest or an answer."""

    base = serializers.UUIDField(allow_null=True, default=None)
    before = serializers.ListField(child=serializers.UUIDField(), max_length=500, default=list)
    name = serializers.CharField(max_length=80)
    place = serializers.CharField(max_length=120)
    gave = serializers.ListField(
        child=serializers.ChoiceField(choices=Gift.choices), max_length=10, default=list
    )
    wants_bed = serializers.BooleanField()
    met_at = serializers.DateTimeField()

    def validate_gave(self, value: list[str]) -> list[str]:
        return [gift.value for gift in Gift if gift in value]


class SentActionSerializer(ActionSerializer):
    """What a phone may send, for the description of the API. Each action is checked alone."""

    base = serializers.UUIDField(allow_null=True, required=False)
    before = serializers.ListField(child=serializers.UUIDField(), required=False)
    name = serializers.CharField(required=False)
    place = serializers.CharField(required=False)
    gave = serializers.ListField(
        child=serializers.ChoiceField(choices=Gift.choices), required=False
    )
    wants_bed = serializers.BooleanField(required=False)
    met_at = serializers.DateTimeField(required=False)


class SyncDescriptionSerializer(Plain):
    staff = serializers.UUIDField()
    actions = SentActionSerializer(many=True)


class SyncSerializer(Plain):
    # Who wrote the records. Two workers may use the same phone.
    staff = serializers.UUIDField()
    actions = serializers.ListField(child=serializers.JSONField(), max_length=ACTIONS_AT_MOST)


class CurrentVersionSerializer(Plain):
    version = serializers.UUIDField()
    name = serializers.CharField()
    place = serializers.CharField()
    gave = serializers.ListField(child=serializers.ChoiceField(choices=Gift.choices))
    wants_bed = serializers.BooleanField()
    changed_at = serializers.DateTimeField()
    changed_by = serializers.CharField()
    changed_by_team = serializers.CharField(allow_null=True)


class SyncResultSerializer(Plain):
    id = serializers.CharField(allow_null=True)
    result = serializers.ChoiceField(choices=RESULTS)
    problem = serializers.ChoiceField(choices=PROBLEMS, allow_null=True)
    current = CurrentVersionSerializer(allow_null=True)


class BedAnswerSerializer(Plain):
    status = serializers.ChoiceField(choices=REQUEST_STATUSES)
    site = serializers.CharField(allow_null=True)
    label = serializers.CharField(allow_null=True)  # type: ignore[assignment]
    until = serializers.DateTimeField(allow_null=True)
    asked_at = serializers.DateTimeField(allow_null=True)


class RideSerializer(Plain):
    team = serializers.CharField()
    at = serializers.DateTimeField(allow_null=True)


class TonightContactSerializer(Plain):
    id = serializers.UUIDField()
    version = serializers.UUIDField()
    name = serializers.CharField()
    place = serializers.CharField()
    gave = serializers.ListField(child=serializers.ChoiceField(choices=Gift.choices))
    wants_bed = serializers.BooleanField()
    met_at = serializers.DateTimeField()
    changed_at = serializers.DateTimeField()
    bed = BedAnswerSerializer()
    ride = RideSerializer(allow_null=True)


class OutreachTonightSerializer(Plain):
    """For one team. It has the people they met, never the guest list."""

    staff = serializers.UUIDField()
    # Someone who tries the demo. Their phone gets two example records and needs no PIN.
    demo_worker = serializers.BooleanField()
    now = serializers.DateTimeField()
    timezone = serializers.CharField()
    team = serializers.CharField(allow_null=True)
    plan = ColdPlanSerializer(allow_null=True)
    contacts = TonightContactSerializer(many=True)


class SyncedSerializer(Plain):
    results = SyncResultSerializer(many=True)
    tonight = OutreachTonightSerializer()


class BedRequestSerializer(Plain):
    id = serializers.UUIDField()
    team = serializers.CharField(allow_blank=True)
    name = serializers.CharField()
    place = serializers.CharField()
    met_at = serializers.DateTimeField()
    timezone = serializers.CharField()


class BedRequestsSerializer(Plain):
    requests = BedRequestSerializer(many=True)
