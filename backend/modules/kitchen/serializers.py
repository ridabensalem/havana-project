"""For the kitchen. Nothing here may name a guest, also not by an id."""

from decimal import Decimal
from typing import Any

from rest_framework import serializers

from modules.guests.api import FoodNeed
from modules.kitchen.models import Cook, MovementKind, Unit
from modules.kitchen.stock import StockStatus

Plain = serializers.Serializer[Any]
REASONS = [
    (kind.value, kind.label)
    for kind in MovementKind
    if kind not in (MovementKind.DELIVERY, MovementKind.TAKEN_BACK)
]


def amount(**more: Any) -> serializers.DecimalField:
    return serializers.DecimalField(max_digits=9, decimal_places=2, coerce_to_string=False, **more)


class KitchenSiteSerializer(Plain):
    slug = serializers.CharField()
    name = serializers.CharField()
    timezone = serializers.CharField()


class DinnerSerializer(Plain):
    at = serializers.TimeField(format="%H:%M")
    guests_in = serializers.IntegerField()
    expected = serializers.IntegerField()
    spare = serializers.IntegerField()
    portions = serializers.IntegerField()
    cold_night = serializers.BooleanField()


class NeedCountSerializer(Plain):
    need = serializers.ChoiceField(choices=FoodNeed.choices)
    guests = serializers.IntegerField()


class FoodNeedsForKitchenSerializer(Plain):
    """Numbers only, and with few guests not even those."""

    few_guests = serializers.BooleanField()
    counts = NeedCountSerializer(many=True, allow_null=True)


class StockRowSerializer(Plain):
    batch = serializers.UUIDField()
    item = serializers.CharField()
    code = serializers.CharField()
    use_by = serializers.DateField(allow_null=True)
    amount = amount()
    unit = serializers.ChoiceField(choices=Unit.choices)
    # How long all usable stock of this item lasts. Empty if there is none.
    days = serializers.IntegerField(allow_null=True)
    status = serializers.ChoiceField(choices=StockStatus.choices)


class StockItemSerializer(Plain):
    id = serializers.UUIDField()
    name = serializers.CharField()
    unit = serializers.ChoiceField(choices=Unit.choices)


class MealDaySerializer(Plain):
    date = serializers.DateField()
    cook = serializers.ChoiceField(choices=Cook.choices)
    sponsor = serializers.CharField(allow_blank=True)
    menu = serializers.CharField(allow_blank=True)
    dinner_at = serializers.TimeField(format="%H:%M")


class KitchenSerializer(Plain):
    site = KitchenSiteSerializer()
    now = serializers.DateTimeField()
    today = serializers.DateField()
    dinner = DinnerSerializer()
    food_needs = FoodNeedsForKitchenSerializer()
    stock = StockRowSerializer(many=True)
    items = StockItemSerializer(many=True)
    week = MealDaySerializer(many=True)


class PlanDaySerializer(Plain):
    cook = serializers.ChoiceField(choices=Cook.choices, required=False)
    sponsor = serializers.CharField(max_length=80, allow_blank=True, required=False)
    menu = serializers.CharField(max_length=200, allow_blank=True, required=False)
    dinner_at = serializers.TimeField(required=False)
    spare = serializers.IntegerField(min_value=0, max_value=500, required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs.get("cook") == Cook.SPONSOR and not attrs.get("sponsor"):
            raise serializers.ValidationError({"sponsor": ["Write who cooks."]})
        return attrs


class DayPlannedSerializer(MealDaySerializer):
    spare = serializers.IntegerField()


class DeliverySerializer(Plain):
    id = serializers.UUIDField()
    item = serializers.CharField()
    unit = serializers.ChoiceField(choices=Unit.choices)
    amount = amount()
    code = serializers.CharField()
    use_by = serializers.DateField(allow_null=True)
    by = serializers.CharField()
    at = serializers.DateTimeField()
    taken_back_at = serializers.DateTimeField(allow_null=True)

    def get_fields(self) -> dict[str, serializers.Field[Any, Any, Any, Any]]:
        # "from" is a word of the language, so it cannot be a line above.
        return {**super().get_fields(), "from": serializers.CharField(allow_blank=True)}


class DeliveriesSerializer(Plain):
    site = KitchenSiteSerializer()
    now = serializers.DateTimeField()
    deliveries = DeliverySerializer(many=True)
    older = serializers.BooleanField()


class DeliveriesQuerySerializer(Plain):
    all = serializers.BooleanField(default=False)


class NewItemSerializer(Plain):
    name = serializers.CharField(max_length=60)
    unit = serializers.ChoiceField(choices=Unit.choices)
    daily_use = amount(min_value=Decimal("0.01"))


class RecordDeliverySerializer(Plain):
    """Either an item from the list, or a new one."""

    item = serializers.UUIDField(required=False)
    new_item = NewItemSerializer(required=False, allow_null=True)
    amount = amount(min_value=Decimal("0.01"))
    code = serializers.CharField(max_length=30, allow_blank=True)
    use_by = serializers.DateField(allow_null=True)
    came_from = serializers.CharField(max_length=80, allow_blank=True)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if bool(attrs.get("item")) == bool(attrs.get("new_item")):
            raise serializers.ValidationError({"item": ["Name one item."]})
        return attrs


class DeliveredSerializer(Plain):
    id = serializers.UUIDField()
    batch = serializers.UUIDField()
    code = serializers.CharField()


class CountedBatchSerializer(Plain):
    batch = serializers.UUIDField()
    # What the page showed. If it changed since, nothing is saved.
    expected = amount()
    counted = amount(min_value=Decimal(0))
    reason = serializers.ChoiceField(choices=REASONS, required=False)


class CountStockSerializer(Plain):
    counts = serializers.ListField(
        child=CountedBatchSerializer(), allow_empty=False, max_length=500
    )

    def validate_counts(self, value: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if len({entry["batch"] for entry in value}) != len(value):
            raise serializers.ValidationError("Count each batch once.")
        return value


class CountedSerializer(Plain):
    counted = serializers.IntegerField()
    changed = serializers.IntegerField()
