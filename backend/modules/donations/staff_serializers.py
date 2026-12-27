"""For the manager. We write down no names, so there are none here."""

from rest_framework import serializers

from modules.access.api import TimeZoneField
from modules.donations.serializers import GoodsSerializer, Plain
from modules.kitchen.api import Unit


class DonationSiteSerializer(Plain):
    name = serializers.CharField()
    timezone = TimeZoneField()


class OpenPromiseSerializer(Plain):
    code = serializers.CharField()
    what = serializers.CharField()
    unit = serializers.ChoiceField(choices=Unit.choices)
    amount = serializers.IntegerField()
    until = serializers.DateField()


class LastGiftSerializer(Plain):
    number = serializers.CharField()
    cents = serializers.IntegerField(allow_null=True)
    goods = GoodsSerializer(allow_null=True)
    given_on = serializers.DateField()
    used_cents = serializers.IntegerField()
    promise = serializers.CharField(allow_blank=True)


class DonationsSerializer(Plain):
    site = DonationSiteSerializer()
    now = serializers.DateTimeField()
    today = serializers.DateField()
    unused_cents = serializers.IntegerField()
    month_cents = serializers.IntegerField()
    promised = OpenPromiseSerializer(many=True)
    gifts = LastGiftSerializer(many=True)


class PurchaseSerializer(Plain):
    # Everyone who gave can read this.
    what = serializers.CharField(max_length=80)
    cents = serializers.IntegerField(min_value=1, max_value=10_000_000)


class BoughtSerializer(Plain):
    id = serializers.UUIDField()


class BroughtSerializer(Plain):
    promise = serializers.CharField(max_length=10, allow_blank=True)
    what = serializers.CharField(max_length=80)
    amount = serializers.IntegerField(min_value=1, max_value=10_000)


class ReceiptNumberSerializer(Plain):
    number = serializers.CharField()
