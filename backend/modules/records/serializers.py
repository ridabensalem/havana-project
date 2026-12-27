from typing import Any

from rest_framework import serializers

from modules.cases.api import Area, Stage
from modules.guests.api import FoodNeed, Need, Purpose, Recipient
from modules.outreach.api import Gift

Plain = serializers.Serializer[Any]


class KeepingFormSerializer(Plain):
    guests = serializers.IntegerField(min_value=1, max_value=120)
    cases = serializers.IntegerField(min_value=1, max_value=120)
    never_stayed = serializers.IntegerField(min_value=1, max_value=120)


class KeepingSerializer(KeepingFormSerializer):
    now = serializers.DateTimeField()
    timezone = serializers.CharField()
    next_run = serializers.DateTimeField()
    next_guests = serializers.IntegerField()
    next_cases = serializers.IntegerField()


class FindGuestSerializer(Plain):
    text = serializers.CharField(max_length=80)


class FoundGuestSerializer(Plain):
    id = serializers.UUIDField()
    name = serializers.CharField()
    is_family = serializers.BooleanField()
    bed = serializers.CharField(allow_null=True)
    since = serializers.DateTimeField(allow_null=True)
    last_night = serializers.DateTimeField(allow_null=True)


class FoundGuestsSerializer(Plain):
    found = FoundGuestSerializer(many=True)
    more = serializers.BooleanField()


class DeleteGuestSerializer(Plain):
    name = serializers.CharField(max_length=80)
    asked = serializers.BooleanField()

    def validate_asked(self, value: bool) -> bool:
        if not value:
            raise serializers.ValidationError("The guest must have asked for this.")
        return value


class CopiedConsentSerializer(Plain):
    purpose = serializers.ChoiceField(choices=Purpose.choices)
    recipient = serializers.ChoiceField(choices=Recipient.choices)
    agreed = serializers.BooleanField()
    answered_at = serializers.DateTimeField()
    ends_on = serializers.DateField(allow_null=True)


class CopiedPersonSerializer(Plain):
    nickname = serializers.CharField()
    legal_name = serializers.CharField(allow_blank=True)
    earlier_names = serializers.ListField(child=serializers.CharField())
    birth_year = serializers.IntegerField(allow_null=True)
    birth_year_about = serializers.BooleanField()
    speaks = serializers.CharField(allow_blank=True)
    is_child = serializers.BooleanField()
    needs = serializers.ListField(child=serializers.ChoiceField(choices=Need.choices))
    food_needs = serializers.ListField(child=serializers.ChoiceField(choices=FoodNeed.choices))
    written_down_at = serializers.DateTimeField()
    consents = CopiedConsentSerializer(many=True)


class CopiedStaySerializer(Plain):
    site = serializers.CharField()
    bed = serializers.CharField()
    since = serializers.DateTimeField()
    until = serializers.DateTimeField(allow_null=True)
    going_to = serializers.CharField(allow_blank=True)


class CopiedStepSerializer(Plain):
    text = serializers.CharField()
    due = serializers.DateField(allow_null=True)
    done_on = serializers.DateField(allow_null=True)


class CopiedGoalSerializer(Plain):
    area = serializers.ChoiceField(choices=Area.choices)
    text = serializers.CharField()
    steps = CopiedStepSerializer(many=True)


class CopiedHelpSerializer(Plain):
    cents = serializers.IntegerField()
    until = serializers.DateField()


class CopiedHomeSerializer(Plain):
    address = serializers.CharField()
    starts_on = serializers.DateField()
    ended_on = serializers.DateField(allow_null=True)
    rent_cents = serializers.IntegerField()
    help = CopiedHelpSerializer(many=True)


class CopiedPlanSerializer(Plain):
    site = serializers.CharField()
    started_at = serializers.DateTimeField()
    stage = serializers.ChoiceField(choices=Stage.choices)
    goals = CopiedGoalSerializer(many=True)
    homes = CopiedHomeSerializer(many=True)


class CopiedMeetingSerializer(Plain):
    """What an outreach team wrote down about them."""

    name = serializers.CharField()
    place = serializers.CharField()
    gave = serializers.ListField(child=serializers.ChoiceField(choices=Gift.choices))
    met_at = serializers.DateTimeField()


class GuestCopySerializer(Plain):
    made_at = serializers.DateTimeField()
    timezone = serializers.CharField()
    name = serializers.CharField()
    people = CopiedPersonSerializer(many=True)
    stays = CopiedStaySerializer(many=True)
    met = CopiedMeetingSerializer(many=True)
    plans = CopiedPlanSerializer(many=True)
