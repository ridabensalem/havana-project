"""The first half is public. It never has an id, a guest or a protected shelter."""

from typing import Any

from rest_framework import serializers

from modules.volunteers.models import Language, Outcome, Skill

Plain = serializers.Serializer[Any]


class PublicShiftSerializer(Plain):
    code = serializers.CharField()
    name = serializers.CharField()
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    site = serializers.CharField(source="site.name")
    timezone = serializers.CharField(source="site.timezone")
    skill = serializers.ChoiceField(choices=Skill.choices, allow_blank=True)
    places_left = serializers.IntegerField()


class PublicShiftsSerializer(Plain):
    shifts = PublicShiftSerializer(many=True)


class AskForShiftSerializer(Plain):
    shift = serializers.SlugField(max_length=120)
    name = serializers.CharField(max_length=80)
    email = serializers.EmailField()
    has_skill = serializers.BooleanField()
    language = serializers.ChoiceField(choices=Language.choices, default=Language.ENGLISH)


class NewLinkSerializer(Plain):
    email = serializers.EmailField()
    language = serializers.ChoiceField(choices=Language.choices, default=Language.ENGLISH)


class LinkSentSerializer(Plain):
    # Only in the demo, which sends no email.
    link = serializers.CharField(allow_null=True)


class LinkKeySerializer(Plain):
    """In the body and not in the address, so that it is never in a log."""

    key = serializers.CharField(max_length=100)


class GiveBackSerializer(LinkKeySerializer):
    shift = serializers.SlugField(max_length=120)


class ShiftNewsSerializer(Plain):
    shift = serializers.CharField()
    outcome = serializers.ChoiceField(choices=Outcome.choices)


class MyShiftSerializer(Plain):
    code = serializers.CharField()
    name = serializers.CharField()
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    site = serializers.CharField()
    timezone = serializers.CharField()
    on_arrival = serializers.CharField(allow_blank=True)
    bring = serializers.ChoiceField(choices=Skill.choices, allow_null=True)
    cancelled = serializers.BooleanField()


class MyShiftsSerializer(Plain):
    first_name = serializers.CharField()
    news = ShiftNewsSerializer(allow_null=True)
    shifts = MyShiftSerializer(many=True)


class ShiftSiteSerializer(Plain):
    slug = serializers.CharField()
    name = serializers.CharField()
    timezone = serializers.CharField()
    protected = serializers.BooleanField()


class PersonOnShiftSerializer(Plain):
    id = serializers.UUIDField()
    name = serializers.CharField()
    email = serializers.EmailField()
    # Empty if the shift needs no paper.
    skill_seen = serializers.BooleanField(allow_null=True)


class SiteShiftSerializer(Plain):
    id = serializers.UUIDField()
    name = serializers.CharField()
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    places = serializers.IntegerField()
    skill = serializers.ChoiceField(choices=Skill.choices, allow_blank=True)
    people = PersonOnShiftSerializer(many=True)


class SiteShiftsSerializer(Plain):
    site = ShiftSiteSerializer()
    now = serializers.DateTimeField()
    shifts = SiteShiftSerializer(many=True)


class PublishShiftSerializer(Plain):
    name = serializers.CharField(max_length=80)
    day = serializers.DateField()
    starts = serializers.TimeField()
    # Before the start means the next morning.
    until = serializers.TimeField()
    places = serializers.IntegerField(min_value=1, max_value=100)
    skill = serializers.ChoiceField(choices=Skill.choices, allow_blank=True)
    on_arrival = serializers.CharField(max_length=200, allow_blank=True)


class ShiftPublishedSerializer(Plain):
    name = serializers.CharField()


class ShiftCancelledSerializer(Plain):
    name = serializers.CharField()
    people = serializers.ListField(child=serializers.CharField())
    # False means that the manager must tell them.
    emailed = serializers.BooleanField()
