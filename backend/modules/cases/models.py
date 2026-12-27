import uuid
from typing import ClassVar

from django.db import models
from django.db.models import Q


class Stage(models.TextChoices):
    """The way home. A case is at the last of these that is done."""

    PLAN_MADE = "plan_made"
    HOME_FOUND = "home_found"
    APPLICATION_ACCEPTED = "application_accepted"
    MOVED_IN = "moved_in"
    STILL_HOME = "still_home"


class Area(models.TextChoices):
    PAPERS = "papers"
    HEALTH = "health"
    INCOME = "income"
    FAMILY = "family"
    HOUSING = "housing"


class After(models.TextChoices):
    """When the team looks how it goes in the new home."""

    WEEK = "week"
    MONTH_1 = "month1"
    MONTH_3 = "month3"
    MONTH_6 = "month6"


class AtHome(models.TextChoices):
    HOME = "home"
    NEEDS_HELP = "needs_help"
    MOVED_OUT = "moved_out"


class Answer(models.TextChoices):
    NONE = "none"
    YES = "yes"
    NO = "no"


class PaperKind(models.TextChoices):
    IDENTITY_CARD = "identity_card"
    PASSPORT = "passport"
    BIRTH_CERTIFICATE = "birth_certificate"
    LETTER = "letter"
    OTHER = "other"


class Row(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True

    def __str__(self) -> str:
        return str(self.pk)  # Never a name or a text, because this ends up in logs.


class Case(Row):
    organisation = models.ForeignKey("access.Organisation", on_delete=models.PROTECT)
    site = models.ForeignKey("access.Site", on_delete=models.PROTECT)
    guest = models.ForeignKey("guests.Guest", on_delete=models.PROTECT, related_name="+")
    stage = models.CharField(max_length=30, choices=Stage.choices, default=Stage.PLAN_MADE)
    # Grows with each change of the plan, so that nobody overwrites a colleague.
    version = models.PositiveIntegerField(default=1)
    started_at = models.DateTimeField()
    # Set while the case is at its last stage, still home. The case is deleted some time later.
    closed_at = models.DateTimeField(null=True, blank=True)


class PartOfCase(Row):
    """Everything in a case names the case, because the database checks access with it."""

    case = models.ForeignKey(Case, on_delete=models.CASCADE)

    class Meta:
        abstract = True


class TeamMember(PartOfCase):
    staff = models.ForeignKey("access.StaffUser", on_delete=models.PROTECT, related_name="+")
    joined_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(
                fields=["case", "staff"], condition=Q(ended_at=None), name="once_in_a_team"
            )
        ]


class Goal(PartOfCase):
    area = models.CharField(max_length=20, choices=Area.choices)
    text = models.CharField(max_length=200)

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["case", "area"], name="one_goal_per_area")
        ]


class Task(PartOfCase):
    """One step towards a goal."""

    goal = models.ForeignKey(Goal, on_delete=models.CASCADE, related_name="tasks")
    text = models.CharField(max_length=200)
    due = models.DateField(null=True, blank=True)
    done_on = models.DateField(null=True, blank=True)
    place = models.PositiveSmallIntegerField(default=0)


class Note(PartOfCase):
    author = models.ForeignKey("access.StaffUser", on_delete=models.PROTECT, related_name="+")
    written_at = models.DateTimeField()


class NoteVersion(PartOfCase):
    """The text of a note. A change adds a version. The database refuses to change one."""

    note = models.ForeignKey(Note, on_delete=models.CASCADE, related_name="versions")
    number = models.PositiveIntegerField()
    text = models.TextField()
    saved_at = models.DateTimeField()

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["note", "number"], name="note_version_once")
        ]


class Referral(PartOfCase):
    to = models.CharField(max_length=120)
    area = models.CharField(max_length=20, choices=Area.choices)
    text = models.TextField()
    remind_on = models.DateField(null=True, blank=True)
    answer = models.CharField(max_length=10, choices=Answer.choices, default=Answer.NONE)
    made_by = models.ForeignKey("access.StaffUser", on_delete=models.PROTECT, related_name="+")
    made_at = models.DateTimeField()


class Paper(PartOfCase):
    """A copy of an identity paper. The content is encrypted with a key of its own."""

    kind = models.CharField(max_length=30, choices=PaperKind.choices)
    content = models.BinaryField()
    content_type = models.CharField(max_length=40)
    size = models.PositiveIntegerField()
    added_by = models.ForeignKey("access.StaffUser", on_delete=models.PROTECT, related_name="+")
    added_at = models.DateTimeField()


class EmergencyAccess(PartOfCase):
    """Someone outside the team may read the case for one hour, and wrote down why."""

    # The manager may see this row but not the case, so it names the site itself.
    site = models.ForeignKey("access.Site", on_delete=models.PROTECT)
    guest = models.ForeignKey("guests.Guest", on_delete=models.PROTECT, related_name="+")
    staff = models.ForeignKey("access.StaffUser", on_delete=models.PROTECT, related_name="+")
    reason = models.CharField(max_length=500)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()


class NoticeSeen(Row):
    access = models.ForeignKey(EmergencyAccess, on_delete=models.CASCADE)
    staff = models.ForeignKey("access.StaffUser", on_delete=models.PROTECT, related_name="+")

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["access", "staff"], name="seen_once")
        ]


class Home(Row):
    """A home to rent. Every case worker of the organisation sees it, the public never does."""

    organisation = models.ForeignKey("access.Organisation", on_delete=models.PROTECT)
    address = models.CharField(max_length=120)
    people = models.PositiveSmallIntegerField()
    # 0 is the ground floor.
    floor = models.PositiveSmallIntegerField()
    # No stairs, or there is a lift.
    step_free = models.BooleanField()
    heating = models.BooleanField()
    rent_cents = models.PositiveIntegerField()
    free_from = models.DateField()
    landlord = models.CharField(max_length=120)
    added_by = models.ForeignKey("access.StaffUser", on_delete=models.PROTECT, related_name="+")
    # Someone else rents it now.
    gone_at = models.DateTimeField(null=True, blank=True)


class Application(PartOfCase):
    """One guest and one home: a visit, then an application, then an answer."""

    home = models.ForeignKey(Home, on_delete=models.PROTECT)
    # The visit is a step of the plan. The day is written there and nowhere else.
    visit = models.OneToOneField(
        Task, on_delete=models.SET_NULL, null=True, related_name="for_home"
    )
    sent_on = models.DateField(null=True, blank=True)
    answer = models.CharField(max_length=10, choices=Answer.choices, default=Answer.NONE)
    answered_on = models.DateField(null=True, blank=True)
    stopped_on = models.DateField(null=True, blank=True)

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(
                fields=["case", "home"],
                condition=Q(stopped_on=None) & ~Q(answer="no"),
                name="one_open_application_per_home",
            )
        ]


class Tenancy(PartOfCase):
    """A guest lives in a home. The database accepts it only after a yes from the landlord."""

    home = models.ForeignKey(Home, on_delete=models.PROTECT)
    application = models.OneToOneField(Application, on_delete=models.CASCADE)
    starts_on = models.DateField()
    ended_on = models.DateField(null=True, blank=True)
    rent_cents = models.PositiveIntegerField()
    # The Welcome Home kit.
    bedding = models.BooleanField(default=False)
    cooking = models.BooleanField(default=False)
    contact = models.BooleanField(default=False)

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(
                fields=["home"], condition=Q(ended_on=None), name="one_household_per_home"
            ),
            models.UniqueConstraint(
                fields=["case"], condition=Q(ended_on=None), name="one_home_per_case"
            ),
        ]


class RentHelp(PartOfCase):
    """What we pay each month. A change adds a row, so what was paid before stays true."""

    tenancy = models.ForeignKey(Tenancy, on_delete=models.CASCADE)
    from_on = models.DateField()
    cents = models.PositiveIntegerField()
    until = models.DateField()


class FollowUp(PartOfCase):
    """A visit after moving in."""

    tenancy = models.ForeignKey(Tenancy, on_delete=models.CASCADE)
    after = models.CharField(max_length=10, choices=After.choices)
    planned_on = models.DateField()
    visited_on = models.DateField(null=True, blank=True)
    visited_by = models.ForeignKey(
        "access.StaffUser", on_delete=models.PROTECT, null=True, related_name="+"
    )
    result = models.CharField(max_length=20, choices=AtHome.choices, blank=True)
    note = models.CharField(max_length=500, blank=True)

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["tenancy", "after"], name="each_follow_up_once")
        ]
