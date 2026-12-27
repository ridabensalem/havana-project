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


class GiveMoneySerializer(Plain):
    """Between 1 and 5,000 euros. More needs a conversation."""

    cents = serializers.IntegerField(min_value=100, max_value=500_000)


class GivenSerializer(Plain):
    # Empty until the payment arrives.
    number = serializers.CharField(allow_null=True)
    cents = serializers.IntegerField()
    given_on = serializers.DateField(allow_null=True)
    # The page of the payment company, if it needs one.
    pay_at = serializers.CharField(allow_blank=True)


class PaidForSerializer(Plain):
    what = serializers.CharField()
    cents = serializers.IntegerField()
    whole = serializers.BooleanField()


class GoodsSerializer(Plain):
    what = serializers.CharField()
    amount = serializers.IntegerField()
    unit = serializers.ChoiceField(choices=Unit.choices)


class ReceiptSerializer(Plain):
    number = serializers.CharField()
    # Money, or else goods.
    cents = serializers.IntegerField(allow_null=True)
    goods = GoodsSerializer(allow_null=True)
    given_on = serializers.DateField()
    paid_for = PaidForSerializer(many=True)
    unused_cents = serializers.IntegerField()
    dinners = serializers.IntegerField(allow_null=True)
