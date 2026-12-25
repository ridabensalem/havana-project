from typing import Any

from rest_framework import serializers

from modules.beds.models import Allocation, Kind, RoomKind, Source

STATUSES = ("free", "held", "occupied", "cleaning", "closed")
WHO = ("guest", "household")

Plain = serializers.Serializer[Any]


class HoldSerializer(Plain):
    bed = serializers.UUIDField()
    guest = serializers.UUIDField(required=False)
    household = serializers.UUIDField(required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if ("guest" in attrs) == ("household" in attrs):
            raise serializers.ValidationError("Name one guest or one household.")
        return attrs


class CheckInSerializer(Plain):
    hold = serializers.UUIDField()


class MoveSerializer(Plain):
    bed = serializers.UUIDField()


class AllocationSerializer(serializers.ModelSerializer[Allocation]):
    kind = serializers.ChoiceField(choices=Kind.choices)
    since = serializers.DateTimeField(source="period.lower")
    ends_at = serializers.DateTimeField(source="period.upper", allow_null=True)

    class Meta:
        model = Allocation
        fields = ("id", "bed", "kind", "since", "ends_at")


class WhoSerializer(Plain):
    type = serializers.ChoiceField(choices=WHO)
    id = serializers.UUIDField()
    name = serializers.CharField()


class BedAllocationSerializer(Plain):
    id = serializers.UUIDField()
    who = WhoSerializer()
    since = serializers.DateTimeField()
    ends_at = serializers.DateTimeField(allow_null=True)


class BoardBedSerializer(Plain):
    id = serializers.UUIDField()
    label = serializers.CharField()  # type: ignore[assignment]
    status = serializers.ChoiceField(choices=STATUSES)
    closed_reason = serializers.CharField(allow_blank=True)
    allocation = BedAllocationSerializer(allow_null=True)


class BoardRoomSerializer(Plain):
    name = serializers.CharField()
    kind = serializers.ChoiceField(choices=RoomKind.choices)
    beds = BoardBedSerializer(many=True)


class WaitingSerializer(Plain):
    who = WhoSerializer()
    adults = serializers.IntegerField(allow_null=True)
    children = serializers.IntegerField(allow_null=True)
    fits = serializers.ListField(child=serializers.ChoiceField(choices=RoomKind.choices))
    source = serializers.ChoiceField(  # type: ignore[assignment]
        choices=Source.choices, allow_null=True
    )
    since = serializers.DateTimeField(allow_null=True)
    coming_by_van = serializers.BooleanField()


class OtherShelterSerializer(Plain):
    """Never more than this, because one of them is protected."""

    name = serializers.CharField()
    protected = serializers.BooleanField()
    free = serializers.IntegerField()


class BoardSiteSerializer(Plain):
    slug = serializers.CharField()
    name = serializers.CharField()
    timezone = serializers.CharField()


class CountsSerializer(Plain):
    all = serializers.IntegerField()
    free = serializers.IntegerField()
    held = serializers.IntegerField()
    occupied = serializers.IntegerField()
    cleaning = serializers.IntegerField()
    closed = serializers.IntegerField()


class BoardSerializer(Plain):
    """For intake workers and managers. It has guest names."""

    site = BoardSiteSerializer()
    now = serializers.DateTimeField()
    counts = CountsSerializer()
    rooms = BoardRoomSerializer(many=True)
    waiting = WaitingSerializer(many=True)
    other_shelters = OtherShelterSerializer(many=True)


def read(serializer: type[Plain], data: Any) -> dict[str, Any]:
    body = serializer(data=data)
    body.is_valid(raise_exception=True)
    values: dict[str, Any] = body.validated_data
    return values
