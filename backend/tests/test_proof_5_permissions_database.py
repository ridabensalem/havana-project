"""Hard problem 5: staff see only what they should. This half asks the database directly.

As if every check in the API were missing: each role reads every type of record with a plain
"all rows" query. A new type of record that is not in READS fails the build.
"""

from datetime import timedelta
from uuid import uuid4

import pytest
from django.apps import apps
from django.core.management import call_command
from django.db import ProgrammingError, connection, transaction
from django.db.models import CharField

from modules.access.api import Role, load_actor
from modules.access.models import Organisation, Site, StaffUser
from modules.core import clock, rls

INTAKE, MANAGER = Role.INTAKE_WORKER, Role.SHELTER_MANAGER
ADMIN, AUDITOR = Role.ORGANISATION_ADMIN, Role.AUDITOR
KITCHEN, OUTREACH = Role.KITCHEN_LEAD, Role.OUTREACH_WORKER
EVERYONE = set(Role)
BED_STAFF = {INTAKE, MANAGER}
NOBODY = set()

# Who can read at least one row, as someone new at the demo shelter. NOBODY means that only
# the system reads it, or only the person it belongs to. Those have a test further down.
READS = {
    "core.AnsweredRequest": NOBODY,
    "core.OutboxEvent": EVERYONE,  # A type and a shelter, nothing else.
    "access.Organisation": EVERYONE,
    "access.Site": EVERYONE,
    "access.RoleAssignment": EVERYONE,  # Their own. Managers and admins see more.
    "access.AuditEvent": {ADMIN, AUDITOR},
    "access.PhoneNotice": {MANAGER},
    "guests.Household": BED_STAFF,
    "guests.Guest": BED_STAFF,
    "guests.GuestAlias": NOBODY,
    "guests.Consent": BED_STAFF,
    "guests.KeptApart": NOBODY,
    "guests.Merge": NOBODY,
    "beds.Room": BED_STAFF | {ADMIN},
    "beds.Bed": BED_STAFF | {ADMIN},
    "beds.Allocation": BED_STAFF,
    "beds.WaitlistEntry": BED_STAFF,
    "beds.Checklist": BED_STAFF,
    "beds.NightCount": NOBODY,
    "beds.ExtraSpace": BED_STAFF,
    "cases.Case": NOBODY,
    "cases.TeamMember": NOBODY,
    "cases.Goal": NOBODY,
    "cases.Task": NOBODY,
    "cases.Note": NOBODY,
    "cases.NoteVersion": NOBODY,
    "cases.Referral": NOBODY,
    "cases.Paper": NOBODY,
    "cases.EmergencyAccess": {MANAGER},
    "cases.NoticeSeen": NOBODY,
    "cases.Home": {Role.CASE_WORKER},
    "cases.Application": NOBODY,
    "cases.Tenancy": NOBODY,
    "cases.RentHelp": NOBODY,
    "cases.FollowUp": NOBODY,
    "outreach.ColdPlan": EVERYONE,
    "outreach.Team": {OUTREACH, MANAGER},
    "outreach.Trip": {MANAGER},
    "outreach.Forecast": EVERYONE,  # Hours and degrees.
    "outreach.Alert": NOBODY,
    "outreach.NightResult": {MANAGER},
    "outreach.TeamMember": NOBODY,
    "outreach.Contact": {MANAGER},  # Only who asked for a bed.
    "outreach.SyncAction": NOBODY,
    "outreach.BedAsk": BED_STAFF,
    "kitchen.MealPlan": {KITCHEN, MANAGER},
    "kitchen.Item": {KITCHEN, MANAGER},
    "kitchen.Batch": {KITCHEN, MANAGER},
    "kitchen.StockMovement": {KITCHEN, MANAGER},
    "volunteers.Shift": {MANAGER},
    "volunteers.Volunteer": {MANAGER},
    "volunteers.HeldSkill": {MANAGER},
    "volunteers.Signup": {MANAGER},
    "volunteers.Link": NOBODY,
    "donations.Pledge": NOBODY,
    "donations.Receipt": {MANAGER},
    "donations.Purchase": {MANAGER},
    "donations.Share": {MANAGER},
    "records.KeepingRules": {ADMIN},
}
# Signing in needs it before anyone has a role, so row-level security cannot guard it. The API
# never returns it as a whole. docs/results.md names this as a weak spot.
OPEN = {"access.StaffUser"}
CASES = {name for name in READS if name.startswith("cases.")} - {
    "cases.EmergencyAccess",
    "cases.NoticeSeen",
    "cases.Home",
}
# Everyone in the organisation, or the shelter itself, by design.
SHARED = {
    "access.Organisation",
    *("outreach.ColdPlan", "outreach.Forecast", "outreach.Team"),
    # Homes to rent and gifts belong to the organisation. They name no guest.
    *("cases.Home", "donations.Receipt", "donations.Purchase", "donations.Share"),
    # A cold night belongs to all shelters together.
    *("outreach.Contact", "outreach.Trip", "outreach.NightResult"),
}


def models():
    found = {model._meta.label: model for model in apps.get_models()}
    return {k: v for k, v in found.items() if v.__module__.startswith("modules.")}


def add(label, **values):
    return models()[label].objects.create(**values)


def rows_of(user=None):
    """Every row that this person can read, for each type of record."""
    context = load_actor(user).context() if user else rls.NOBODY
    with rls.acting(context):
        return {
            label: set(model._base_manager.values_list("pk", flat=True))
            for label, model in models().items()
        }


@pytest.fixture
def filled(world):
    """The demo evening, and one row of everything that it does not have."""
    call_command("seed_demo")
    now = clock.now()
    with rls.system():
        site = Site.objects.select_related("organisation").get(slug="harbour-street")
        guests = models()["guests.Guest"].objects.order_by("pk")
        one, other = guests[0], guests[1]
        case = models()["cases.Case"].objects.first()
        contact = models()["outreach.Contact"].objects.first()
        staff = models()["cases.TeamMember"].objects.first().staff
        by = {"case": case, "site": site, "guest": case.guest, "staff": staff}
        add(
            "core.AnsweredRequest", staff_id=staff.pk, key="k", fingerprint="f", status=200,
            body={}, created_at=now,
        )  # fmt: skip
        add("access.PhoneNotice", site=site, person=staff, removed_by=staff, how="Met", at=now)
        add("guests.GuestAlias", guest=one, nickname="Invented")
        add("guests.KeptApart", one=one, other=other)
        add("guests.Merge", kept=one, merged=other, site_id=site.pk, made_at=now, moved={})
        add(
            "cases.Referral", case=case, to="Clinic", area="health", text="A cough",
            made_by=staff, made_at=now,
        )  # fmt: skip
        add(
            "cases.Paper", case=case, kind="passport", content=b"x", content_type="image/png",
            size=1, added_by=staff, added_at=now,
        )  # fmt: skip
        access = add(
            "cases.EmergencyAccess", **by, reason="Invented", starts_at=now,
            ends_at=now + timedelta(hours=1),
        )  # fmt: skip
        add("cases.NoticeSeen", access=access, staff=staff)
        waiting = models()["beds.WaitlistEntry"].objects.filter(site=site, guest__isnull=False)
        add(
            "outreach.BedAsk", contact=contact, site=site, name="Invented", place="Here",
            met_at=now, asked_at=now, guest=waiting.first().guest,
        )  # fmt: skip
        add("volunteers.Link", fingerprint="f", email="new@example.org", created_at=now)
        add("access.AuditEvent", at=now, action="test", organisation=site.organisation)
        add(
            "outreach.NightResult", organisation=site.organisation, night=now.date(), asked=1,
            have_bed=1, on_the_way=0, turned_away=0, counted_at=now,
        )  # fmt: skip
        add("records.KeepingRules", organisation=site.organisation)
        applied = models()["cases.Application"].objects.filter(case=case).first()
        applied = applied or add(
            "cases.Application", case=case, home=models()["cases.Home"].objects.first()
        )
        applied.answer = "yes"
        applied.save()
        lives = add(
            "cases.Tenancy", case=case, home=applied.home, application=applied,
            starts_on=now.date(), rent_cents=1,
        )  # fmt: skip
        add("cases.RentHelp", case=case, tenancy=lives, from_on=now, cents=1, until=now)
        add("cases.FollowUp", case=case, tenancy=lives, after="week", planned_on=now)
    world.demo, world.demo_team_member = site, staff
    return world


def test_every_type_of_record_is_in_the_table():
    assert set(models()) == set(READS) | OPEN


def test_every_table_has_row_level_security(db):
    with connection.cursor() as cursor:
        cursor.execute("SELECT relname FROM pg_class WHERE relkind = 'r' AND relrowsecurity")
        guarded = {name for (name,) in cursor.fetchall()}
    without = {label for label, model in models().items() if model._meta.db_table not in guarded}
    assert without == OPEN


def test_proof_5_permissions_every_role_against_every_type_of_record(filled):
    with rls.system():
        empty = [name for name, model in models().items() if not model._base_manager.exists()]
    # Only auditors and admins read audit events, not even the system. READS checks them.
    assert set(empty) <= {"access.AuditEvent"}, "A table without rows proves nothing."
    readers = {label: set() for label in READS}
    for role in Role:
        user = filled.staff(role, organisation=filled.demo.organisation, site=filled.demo)
        for label, rows in rows_of(user).items():
            if rows and label in READS:
                readers[label].add(role)
    assert readers == READS


def test_proof_5_permissions_without_a_role_there_is_nothing(filled):
    for user in (None, filled.staff()):
        assert {label for label, rows in rows_of(user).items() if rows} == OPEN


@pytest.mark.parametrize("role", Role)
def test_proof_5_permissions_never_another_organisation(filled, role):
    """Everything in `filled` belongs to the demo, apart from two empty organisations."""
    user = filled.staff(role, organisation=filled.theirs, site=filled.elsewhere)
    with rls.system():
        ours = {str(filled.elsewhere.pk), str(filled.theirs.pk)}
    for label, rows in rows_of(user).items():
        if label in OPEN or label in ("access.RoleAssignment", "access.AuditEvent"):
            continue
        assert {str(row) for row in rows} <= ours, label
    with rls.acting(load_actor(user).context()):
        for label in ("access.RoleAssignment", "access.AuditEvent"):
            organisations = models()[label].objects.values_list("organisation", flat=True)
            assert set(organisations) <= {filled.theirs.pk}, label


@pytest.mark.parametrize("role", [INTAKE, MANAGER, KITCHEN, Role.CASE_WORKER, Role.VOLUNTEER])
def test_proof_5_permissions_never_another_shelter(filled, role):
    """The same job at two shelters of one organisation. They share no row."""
    with rls.system():
        linden = Site.objects.select_related("organisation").get(slug="linden-house")
    at = [
        rows_of(filled.staff(role, organisation=linden.organisation, site=site))
        for site in (filled.demo, linden)
    ]
    shared = {label for label in READS if at[0][label] & at[1][label]}
    # Some guests of the past slept at both shelters, so both may know them.
    assert shared <= SHARED | {"guests.Guest", "guests.Consent"}, shared


def test_proof_5_permissions_a_case_is_open_for_its_team_only(filled):
    mine = rows_of(filled.demo_team_member)
    assert {label for label in CASES if mine[label]} == CASES
    colleague = filled.staff(
        Role.CASE_WORKER, organisation=filled.demo.organisation, site=filled.demo
    )
    theirs = rows_of(colleague)
    assert {label for label in CASES if theirs[label]} == set()


@pytest.mark.parametrize("role", Role)
def test_proof_5_permissions_nobody_changes_what_they_cannot_read(filled, role):
    """An update reaches only rows that the person may read, and mostly none at all."""
    user = filled.staff(role, organisation=filled.demo.organisation, site=filled.demo)
    readable = rows_of(user)
    for label, model in models().items():
        if label in OPEN or readable[label]:
            continue
        with rls.acting(load_actor(user).context()):
            try:
                with transaction.atomic():
                    key = model._meta.pk
                    value = str(uuid4())[:20] if isinstance(key, CharField) else uuid4()
                    changed = model._base_manager.update(**{key.attname: value})
            except ProgrammingError:
                changed = 0  # The app user may not update this table at all.
        assert changed == 0, label


def test_the_table_that_is_open_holds_staff_only(filled):
    """If it ever gets a field about guests, this test asks for a policy first."""
    assert {field.name for field in StaffUser._meta.fields} <= {
        *("id", "email", "name", "password", "last_login", "is_active"),
        *("ended_at", "first_password_until", "made_with"),
    }
    assert Organisation.objects.count() == 0
