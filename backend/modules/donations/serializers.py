"""All of this is public. It never says who gave, who promised or who received."""

from typing import Any

from rest_framework import serializers

from modules.kitchen.api import Unit

Plain = serializers.Serializer[Any]


class PublicNeedSerializer(Plain):
    code = serializers.CharField()
    name = serializers.CharField()
    unit = serializers.ChoiceField(choices=Unit.choices)
    needed = serializers.IntegerField()
    promised = serializers.IntegerField()


class NeedsSerializer(Plain):
    needs = PublicNeedSerializer(many=True)


class MakePromiseSerializer(Plain):
    need = serializers.SlugField(max_length=80)
    amount = serializers.IntegerField(min_value=1, max_value=10_000)


class PromisedSerializer(Plain):
    code = serializers.CharField()
    amount = serializers.IntegerField()
    until = serializers.DateField()


class PaidForSerializer(Plain):
    what = serializers.CharField()
    euros = serializers.IntegerField()


class ReceiptSerializer(Plain):
    number = serializers.CharField()
    euros = serializers.IntegerField()
    given_on = serializers.DateField()
    paid_for = PaidForSerializer(many=True)
    dinners = serializers.IntegerField()
