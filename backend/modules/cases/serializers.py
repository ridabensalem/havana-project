from typing import Any

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from modules.cases.models import Answer, Area, PaperKind, Stage

HOW = ("team", "with_reason", "bed_details")
REMINDER_KINDS = ("step", "referral", "at_home")
MOST_STEPS = 50
BIGGEST_PAPER = 10 * 1024 * 1024
# The first bytes decide. The name and type that a browser sends prove nothing.
FIRST_BYTES = {
    b"\xff\xd8\xff": "image/jpeg",
    b"\x89PNG\r\n\x1a\n": "image/png",
    b"%PDF-": "application/pdf",
}

Plain = serializers.Serializer[Any]


class CaseSiteSerializer(Plain):
    name = serializers.CharField()
    timezone = serializers.CharField()


class StepShownSerializer(Plain):
    id = serializers.UUIDField()
    text = serializers.CharField()
    due = serializers.DateField(allow_null=True)
    done_on = serializers.DateField(allow_null=True)
    # A visit to a home that we know.
    home = serializers.BooleanField()


class MyCaseSerializer(Plain):
    id = serializers.UUIDField()
    guest = serializers.CharField()
    bed = serializers.CharField(allow_null=True)
    day = serializers.IntegerField(allow_null=True)
    team = serializers.ListField(child=serializers.CharField())
    next = StepShownSerializer(allow_null=True)


class WithoutPlanSerializer(Plain):
    """No more than staff need to start a plan."""

    guest = serializers.UUIDField()
    name = serializers.CharField()
    bed = serializers.CharField()
    day = serializers.IntegerField()


class MyCasesSerializer(Plain):
    site = CaseSiteSerializer()
    now = serializers.DateTimeField()
    cases = MyCaseSerializer(many=True)
    without_plan = WithoutPlanSerializer(many=True)


class ColleagueSerializer(Plain):
    id = serializers.UUIDField()
    name = serializers.CharField()


class ToStartSerializer(WithoutPlanSerializer):
    site = CaseSiteSerializer()
    colleagues = ColleagueSerializer(many=True)


class TeamMemberSerializer(ColleagueSerializer):
    short = serializers.CharField()
    me = serializers.BooleanField()


class GoalShownSerializer(Plain):
    area = serializers.ChoiceField(choices=Area.choices)
    text = serializers.CharField()
    steps = StepShownSerializer(many=True)


class CaseNoteSerializer(Plain):
    id = serializers.UUIDField()
    by = serializers.CharField()
    mine = serializers.BooleanField()
    written_at = serializers.DateTimeField()
    text = serializers.CharField()
    version = serializers.IntegerField()


class OpenedBySerializer(Plain):
    name = serializers.CharField()
    how = serializers.ChoiceField(choices=HOW)
    at = serializers.DateTimeField()


class StaySerializer(Plain):
    bed = serializers.CharField()
    since = serializers.DateTimeField()
    until = serializers.DateTimeField(allow_null=True)


class CasePlanSerializer(Plain):
    """For the case team, and for one hour for someone who wrote a reason."""

    id = serializers.UUIDField()
    guest = serializers.CharField()
    speaks = serializers.CharField()
    site = CaseSiteSerializer()
    now = serializers.DateTimeField()
    stay = StaySerializer(allow_null=True)
    day = serializers.IntegerField(allow_null=True)
    stage = serializers.ChoiceField(choices=Stage.choices)
    version = serializers.IntegerField()
    goals = GoalShownSerializer(many=True)
    team = TeamMemberSerializer(many=True)
    colleagues = ColleagueSerializer(many=True)
    notes = CaseNoteSerializer(many=True)
    opened_by = OpenedBySerializer(many=True)
    # Set for someone who is not in the team. They may read but not change anything.
    reading_until = serializers.DateTimeField(allow_null=True)


class StepSavedSerializer(Plain):
    id = serializers.UUIDField(required=False)
    text = serializers.CharField(max_length=200)
    due = serializers.DateField(allow_null=True, default=None)


class GoalSavedSerializer(Plain):
    area = serializers.ChoiceField(choices=Area.choices)
    text = serializers.CharField(max_length=200)
    steps = StepSavedSerializer(many=True, default=list)

    def validate_steps(self, steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if len(steps) > MOST_STEPS:
            raise serializers.ValidationError("Too many steps.")
        return steps


def _areas_once(goals: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if len({goal["area"] for goal in goals}) != len(goals):
        raise serializers.ValidationError("Each area has one goal.")
    return goals


class StartCaseSerializer(Plain):
    guest = serializers.UUIDField()
    goals = GoalSavedSerializer(many=True, default=list)
    team = serializers.ListField(child=serializers.UUIDField(), default=list, max_length=20)

    def validate_goals(self, goals: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return _areas_once(goals)


class ChangePlanSerializer(Plain):
    version = serializers.IntegerField()
    stage = serializers.ChoiceField(choices=Stage.choices)
    goals = GoalSavedSerializer(many=True)

    def validate_goals(self, goals: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return _areas_once(goals)


class SavedSerializer(Plain):
    id = serializers.UUIDField()


class JoinSerializer(Plain):
    staff = serializers.UUIDField()


class TickSerializer(Plain):
    done = serializers.BooleanField()


class WriteNoteSerializer(Plain):
    text = serializers.CharField(max_length=5000)


class ChangeNoteSerializer(WriteNoteSerializer):
    version = serializers.IntegerField()


class HeadingSerializer(Plain):
    id = serializers.UUIDField()
    guest = serializers.CharField()
    bed = serializers.CharField(allow_null=True)
    site = CaseSiteSerializer()
    now = serializers.DateTimeField()
    team = serializers.ListField(child=serializers.CharField())


class OlderVersionSerializer(Plain):
    number = serializers.IntegerField()
    text = serializers.CharField()
    saved_at = serializers.DateTimeField()


class NoteVersionsSerializer(Plain):
    case = HeadingSerializer()
    by = serializers.CharField()
    mine = serializers.BooleanField()
    written_at = serializers.DateTimeField()
    text = serializers.CharField()
    version = serializers.IntegerField()
    older = OlderVersionSerializer(many=True)


class MakeReferralSerializer(Plain):
    to = serializers.CharField(max_length=120)
    area = serializers.ChoiceField(choices=Area.choices)
    text = serializers.CharField(max_length=2000)
    remind_on = serializers.DateField(allow_null=True, default=None)
    agreed = serializers.BooleanField(allow_null=True, default=None)

    def validate_agreed(self, agreed: bool | None) -> bool:
        return _must_agree(agreed)


def _must_agree(agreed: bool | None) -> bool:
    if not agreed:
        raise serializers.ValidationError("The guest must agree first.")
    return True


class ReferralListedSerializer(Plain):
    id = serializers.UUIDField()
    to = serializers.CharField()
    made_at = serializers.DateTimeField()
    answer = serializers.ChoiceField(choices=Answer.choices)


class ReferralsSerializer(Plain):
    case = HeadingSerializer()
    referrals = ReferralListedSerializer(many=True)


class ReferralSerializer(ReferralListedSerializer):
    case = HeadingSerializer()
    text = serializers.CharField()
    by = serializers.CharField()
    phone = serializers.CharField()
    remind_on = serializers.DateField(allow_null=True)


class AnswerSerializer(Plain):
    answer = serializers.ChoiceField(choices=Answer.choices)


class PaperShownSerializer(Plain):
    """Never the picture itself. Opening one is a call of its own, and is recorded."""

    id = serializers.UUIDField()
    kind = serializers.ChoiceField(choices=PaperKind.choices)
    by = serializers.CharField()
    added_at = serializers.DateTimeField()


class PapersSerializer(Plain):
    case = HeadingSerializer()
    papers = PaperShownSerializer(many=True)


@extend_schema_field(OpenApiTypes.BINARY)
class UploadField(serializers.FileField):
    """The client sends a file, not the address of one."""


class AddPaperSerializer(Plain):
    kind = serializers.ChoiceField(choices=PaperKind.choices)
    file = UploadField()
    agreed = serializers.BooleanField()

    def validate_agreed(self, agreed: bool | None) -> bool:
        return _must_agree(agreed)

    def validate_file(self, file: Any) -> dict[str, Any]:
        if file.size > BIGGEST_PAPER:
            raise serializers.ValidationError("The file is larger than 10 MB.")
        content = file.read()
        for first, content_type in FIRST_BYTES.items():
            if content.startswith(first):
                return {"content": content, "content_type": content_type}
        raise serializers.ValidationError("Only a photo (JPEG or PNG) or a PDF.")


class ReminderSerializer(Plain):
    kind = serializers.ChoiceField(choices=REMINDER_KINDS)
    id = serializers.UUIDField()
    # The step, where the referral went, or the address of the new home.
    text = serializers.CharField()
    area = serializers.ChoiceField(choices=Area.choices)
    due = serializers.DateField()
    case = serializers.UUIDField()
    # Set for a visit after moving in.
    tenancy = serializers.UUIDField(default=None, allow_null=True)
    guest = serializers.CharField()


class RemindersSerializer(Plain):
    site = CaseSiteSerializer()
    now = serializers.DateTimeField()
    today = serializers.DateField()
    reminders = ReminderSerializer(many=True)


class EmergencySerializer(Plain):
    who = serializers.CharField(max_length=80)
    reason = serializers.CharField(max_length=500, min_length=10)


class EmergencyOpenedSerializer(Plain):
    # Empty if the name or bed did not lead to exactly one case.
    case = serializers.UUIDField(allow_null=True)
    found = serializers.IntegerField()


class NoticeSerializer(Plain):
    """The manager learns who, when and why, and nothing from the case."""

    id = serializers.UUIDField()
    staff = serializers.CharField()
    guest = serializers.CharField()
    at = serializers.DateTimeField()
    timezone = serializers.CharField()
    reason = serializers.CharField()


class NoticesSerializer(Plain):
    notices = NoticeSerializer(many=True)
