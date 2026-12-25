from typing import Any

from rest_framework import serializers

from modules.beds.models import Allocation, Kind, RoomKind, Source
from modules.core import clock
from modules.guests.api import Need, Purpose, Recipient

STATUSES = ("free", "held", "occupied", "cleaning", "closed")
WHO = ("guest", "household")
HERE = ("waiting", "staying")
FAMILY_AT_MOST = 12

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


class ConsentAnswerSerializer(Plain):
    purpose = serializers.ChoiceField(choices=Purpose.choices)
    agreed = serializers.BooleanField()


class FamilyMemberSerializer(Plain):
    """Someone who is here already, or a nickname."""

    guest = serializers.UUIDField(required=False)
    nickname = serializers.CharField(max_length=80, required=False)
    is_child = serializers.BooleanField(default=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if ("guest" in attrs) == ("nickname" in attrs):
            raise serializers.ValidationError("Name one guest or one nickname.")
        return attrs


class DraftSerializer(Plain):
    """What the form knows so far."""

    site = serializers.SlugField()
    # Someone on the waiting list whose record this form completes.
    guest = serializers.UUIDField(required=False)
    nickname = serializers.CharField(max_length=80, allow_blank=True, default="")
    legal_name = serializers.CharField(max_length=160, allow_blank=True, default="")
    birth_year = serializers.IntegerField(min_value=1900, allow_null=True, default=None)
    birth_year_about = serializers.BooleanField(default=False)
    speaks = serializers.CharField(max_length=160, allow_blank=True, default="")
    needs = serializers.ListField(
        child=serializers.ChoiceField(choices=Need.choices), max_length=10, default=list
    )
    # The kinds of room that suit them. Empty if nobody has asked yet.
    fits = serializers.ListField(
        child=serializers.ChoiceField(choices=RoomKind.choices), max_length=4, default=list
    )
    family = FamilyMemberSerializer(many=True, default=list)

    def validate_family(self, value: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if len(value) > FAMILY_AT_MOST:
            raise serializers.ValidationError("This family is too large for one form.")
        return value

    def validate_birth_year(self, value: int | None) -> int | None:
        if value and value > clock.now().year:
            raise serializers.ValidationError("This year is in the future.")
        return value


class RegistrationSerializer(DraftSerializer):
    nickname = serializers.CharField(max_length=80)
    consents = ConsentAnswerSerializer(many=True, default=list)
    # A person decided that this is the same guest.
    same_as = serializers.UUIDField(required=False)
    beds = serializers.ListField(
        child=serializers.UUIDField(), max_length=1 + FAMILY_AT_MOST, default=list
    )
    first_suggestion = serializers.UUIDField(required=False)
    why_not_first = serializers.CharField(max_length=300, allow_blank=True, default="")

    def validate_consents(self, value: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if len({answer["purpose"] for answer in value}) != len(value):
            raise serializers.ValidationError("Answer each question once.")
        return value


class RegisteredSerializer(Plain):
    """No names, because a repeat of the request gets this answer again."""

    guest = serializers.UUIDField()
    merge = serializers.UUIDField(allow_null=True)
    beds = serializers.ListField(child=serializers.UUIDField())
    ends_at = serializers.DateTimeField(allow_null=True)


class LastStaySerializer(Plain):
    site = serializers.CharField()
    on = serializers.DateField()


class MatchSerializer(Plain):
    guest = serializers.UUIDField()
    nickname = serializers.CharField()
    birth_year = serializers.IntegerField(allow_null=True)
    birth_year_about = serializers.BooleanField()
    speaks = serializers.CharField(allow_blank=True)
    here = serializers.ChoiceField(choices=HERE, allow_null=True)
    last_stay = LastStaySerializer(allow_null=True)
    reasons = serializers.ListField(child=serializers.CharField())


class MatchesSerializer(Plain):
    matches = MatchSerializer(many=True)


class ReasonSerializer(Plain):
    code = serializers.CharField()
    value = serializers.CharField(allow_null=True)


class SuggestedBedSerializer(Plain):
    bed = serializers.UUIDField()
    label = serializers.CharField()  # type: ignore[assignment]


class SuggestionSerializer(Plain):
    beds = SuggestedBedSerializer(many=True)
    room = serializers.CharField()
    site = serializers.CharField()
    # At another shelter.
    elsewhere = serializers.BooleanField()
    # False while the bed is being cleaned. It cannot be held yet.
    ready = serializers.BooleanField()
    good = ReasonSerializer(many=True)
    bad = ReasonSerializer(many=True)


class SuggestionsSerializer(Plain):
    suggestions = SuggestionSerializer(many=True)


class ConsentOptionSerializer(Plain):
    purpose = serializers.ChoiceField(choices=Purpose.choices)
    recipient = serializers.ChoiceField(choices=Recipient.choices)
    ends_on = serializers.DateField(allow_null=True)


class ConsentOptionsSerializer(Plain):
    shelters = serializers.IntegerField()
    options = ConsentOptionSerializer(many=True)


def read(serializer: type[Plain], data: Any) -> dict[str, Any]:
    body = serializer(data=data)
    body.is_valid(raise_exception=True)
    values: dict[str, Any] = body.validated_data
    return values
