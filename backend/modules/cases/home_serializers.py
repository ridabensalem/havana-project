"""Homes and who lives there. Rents are in cents."""

from datetime import timedelta
from typing import Any

from rest_framework import serializers

from modules.cases.models import After, Answer, AtHome
from modules.cases.serializers import CaseSiteSerializer, Plain
from modules.core import clock

MOST_CENTS = 1_000_000


class HomeFormSerializer(Plain):
    address = serializers.CharField(max_length=120)
    people = serializers.IntegerField(min_value=1, max_value=20)
    floor = serializers.IntegerField(min_value=0, max_value=99)
    step_free = serializers.BooleanField()
    heating = serializers.BooleanField()
    rent_cents = serializers.IntegerField(min_value=1, max_value=MOST_CENTS)
    free_from = serializers.DateField()
    landlord = serializers.CharField(max_length=120)


class ChangeHomeSerializer(HomeFormSerializer):
    gone = serializers.BooleanField(default=False)


class HomeApplicationSerializer(Plain):
    """Of a guest of my case teams."""

    id = serializers.UUIDField()
    case = serializers.UUIDField()
    guest = serializers.CharField()
    visit_on = serializers.DateField(allow_null=True)
    visited_on = serializers.DateField(allow_null=True)
    sent_on = serializers.DateField(allow_null=True)
    answer = serializers.ChoiceField(choices=Answer.choices)
    answered_on = serializers.DateField(allow_null=True)


class HomeFactsSerializer(Plain):
    id = serializers.UUIDField()
    address = serializers.CharField()
    people = serializers.IntegerField()
    floor = serializers.IntegerField()
    step_free = serializers.BooleanField()
    heating = serializers.BooleanField()
    rent_cents = serializers.IntegerField()
    free_from = serializers.DateField()
    applications = HomeApplicationSerializer(many=True)


class FreeHomeSerializer(HomeFactsSerializer):
    # How many guests of other case teams apply. Not who.
    others = serializers.SerializerMethodField()

    def get_others(self, row: dict[str, Any]) -> int:
        return len(row["others"])


class LivedInSerializer(Plain):
    id = serializers.UUIDField()
    guest = serializers.CharField()
    address = serializers.CharField()
    starts_on = serializers.DateField()
    help_until = serializers.DateField(allow_null=True)
    next_visit = serializers.DateField(allow_null=True)


class HomesSerializer(Plain):
    site = CaseSiteSerializer()
    now = serializers.DateTimeField()
    today = serializers.DateField()
    homes = FreeHomeSerializer(many=True)
    lived_in = LivedInSerializer(many=True)


class OtherApplicationSerializer(Plain):
    sent_on = serializers.DateField(allow_null=True)


class LookingGuestSerializer(Plain):
    case = serializers.UUIDField()
    guest = serializers.CharField()
    elsewhere = serializers.IntegerField()


class HomePageSerializer(HomeFactsSerializer):
    landlord = serializers.CharField()
    taken = serializers.BooleanField()
    site = CaseSiteSerializer()
    now = serializers.DateTimeField()
    today = serializers.DateField()
    others = OtherApplicationSerializer(many=True)
    guests = LookingGuestSerializer(many=True)
    me = serializers.CharField()


class PlanVisitSerializer(Plain):
    case = serializers.CharField(max_length=40)
    day = serializers.DateField()
    # The step in the plan, in the language of the person who writes it.
    step = serializers.CharField(max_length=200)


class LandlordAnswerSerializer(Plain):
    yes = serializers.BooleanField()


class MoveInSerializer(Plain):
    starts_on = serializers.DateField()
    rent_cents = serializers.IntegerField(min_value=1, max_value=MOST_CENTS)
    help_cents = serializers.IntegerField(min_value=0, max_value=MOST_CENTS)
    help_until = serializers.DateField(allow_null=True)
    bedding = serializers.BooleanField()
    cooking = serializers.BooleanField()
    contact = serializers.BooleanField()

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        today, start, until = clock.now().date(), attrs["starts_on"], attrs["help_until"]
        if not today - timedelta(days=60) <= start <= today + timedelta(days=366):
            raise serializers.ValidationError({"starts_on": "This day is too far away."})
        if attrs["help_cents"] > attrs["rent_cents"]:
            raise serializers.ValidationError({"help_cents": "This is more than the rent."})
        if attrs["help_cents"] and (until is None or until < start):
            raise serializers.ValidationError({"help_until": "Give a day after moving in."})
        return attrs


class RentHelpSerializer(Plain):
    cents = serializers.IntegerField(min_value=0, max_value=MOST_CENTS)
    until = serializers.DateField()


class FollowUpSerializer(Plain):
    id = serializers.UUIDField()
    after = serializers.ChoiceField(choices=After.choices)
    planned_on = serializers.DateField()
    visited_on = serializers.DateField(allow_null=True)
    by = serializers.CharField(allow_blank=True)
    result = serializers.ChoiceField(choices=AtHome.choices, allow_null=True)
    note = serializers.CharField(allow_blank=True)


class AtHomeSerializer(Plain):
    id = serializers.UUIDField()
    case = serializers.UUIDField()
    guest = serializers.CharField()
    address = serializers.CharField()
    site = CaseSiteSerializer()
    now = serializers.DateTimeField()
    today = serializers.DateField()
    starts_on = serializers.DateField()
    ended_on = serializers.DateField(allow_null=True)
    rent_cents = serializers.IntegerField()
    help = RentHelpSerializer(allow_null=True)
    paid_cents = serializers.IntegerField()
    paid_months = serializers.IntegerField()
    team = serializers.ListField(child=serializers.CharField())
    visits = FollowUpSerializer(many=True)


class WriteVisitSerializer(Plain):
    result = serializers.ChoiceField(choices=AtHome.choices)
    note = serializers.CharField(max_length=500, allow_blank=True, default="")
