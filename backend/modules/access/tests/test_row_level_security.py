"""The database refuses on its own, even when the API check is skipped or wrong."""

from datetime import UTC, datetime, timedelta

import pytest
from django.db import DatabaseError, connection, transaction

from modules.access import api, views
from modules.access.models import AuditEvent, Organisation, Role, RoleAssignment, Site
from modules.access.policies import AnyStaff
from modules.access.tests.helpers import signed_in
from modules.core import clock, rls


def acting(user):
    return rls.acting(api.load_actor(user).context())


def test_database_refuses_another_sites_rows(world):
    with acting(world.staff(Role.INTAKE_WORKER, site=world.here)):
        assert list(Site.objects.all()) == [world.here]
        assert not Site.objects.filter(pk=world.there.pk).exists()


def test_database_refuses_another_organisation(world):
    world.staff(Role.INTAKE_WORKER, organisation=world.theirs, site=world.elsewhere)
    with acting(world.staff(Role.ORGANISATION_ADMIN)):
        assert set(Site.objects.all()) == {world.here, world.there}
        assert list(Organisation.objects.all()) == [world.ours]
        assert not RoleAssignment.objects.filter(organisation=world.theirs).exists()


def test_without_a_context_there_are_no_rows(world):
    world.staff(Role.INTAKE_WORKER)
    for model in (Organisation, Site, RoleAssignment, AuditEvent):
        assert model.objects.count() == 0, model


def test_context_ends_with_the_block_and_after_an_error(world):
    with acting(world.staff(Role.INTAKE_WORKER)):
        assert Site.objects.count() == 1
    assert Site.objects.count() == 0
    with pytest.raises(ValueError, match="oops"), acting(world.staff(Role.INTAKE_WORKER)):
        raise ValueError("oops")
    assert Site.objects.count() == 0


def test_a_role_at_one_site_gives_nothing_at_another(world):
    """Manager here and kitchen lead there must not become manager there."""
    user = world.staff(Role.SHELTER_MANAGER, site=world.here)
    colleague = world.staff(Role.INTAKE_WORKER, site=world.there)
    with rls.system():
        RoleAssignment.objects.create(
            staff=user,
            role=Role.KITCHEN_LEAD,
            organisation=world.ours,
            site=world.there,
            starts_at=datetime(2020, 1, 1, tzinfo=UTC),
        )
    with acting(user):
        assert Site.objects.count() == 2
        assert not RoleAssignment.objects.filter(staff=colleague).exists()


def test_staff_cannot_give_themselves_a_role(world):
    user = world.staff(Role.INTAKE_WORKER)
    with acting(user), pytest.raises(DatabaseError), transaction.atomic():
        RoleAssignment.objects.create(
            staff=user,
            role=Role.AUDITOR,
            organisation=world.ours,
            starts_at=clock.now(),
        )


def test_audit_list_stays_inside_the_organisation_when_the_api_check_is_removed(world, monkeypatch):
    """The endpoint's own policy is replaced by one that lets everybody in."""
    api.record("test", organisation_id=world.theirs.pk)
    api.record("test", organisation_id=world.ours.pk)
    monkeypatch.setattr(views.AuditEventsView, "policy", AnyStaff())
    kitchen = signed_in(world.staff(Role.KITCHEN_LEAD)).get("/api/v1/audit-events")
    assert kitchen.status_code == 200
    assert kitchen.json()["results"] == []
    auditor = signed_in(world.staff(Role.AUDITOR)).get("/api/v1/audit-events").json()["results"]
    assert "test" in [event["action"] for event in auditor]
    assert len([event for event in auditor if event["action"] == "test"]) == 1


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE access_auditevent SET action = 'changed'",
        "DELETE FROM access_auditevent",
        "TRUNCATE access_auditevent",
    ],
)
def test_audit_events_cannot_be_changed_or_deleted(world, statement):
    api.record("test", organisation_id=world.ours.pk)
    with (
        rls.system(),
        pytest.raises(DatabaseError, match="permission denied"),
        transaction.atomic(),
        connection.cursor() as cursor,
    ):
        cursor.execute(statement)


def test_staff_cannot_write_audit_events_in_someone_elses_name(world):
    other = world.staff(Role.INTAKE_WORKER)
    with (
        acting(world.staff(Role.INTAKE_WORKER)),
        pytest.raises(DatabaseError),
        transaction.atomic(),
    ):
        AuditEvent.objects.create(
            at=clock.now(), action="test", organisation=world.ours, staff=other
        )


def test_site_must_belong_to_the_same_organisation(world):
    with rls.system(), pytest.raises(DatabaseError), transaction.atomic():
        RoleAssignment.objects.create(
            staff=world.staff(),
            role=Role.KITCHEN_LEAD,
            organisation=world.ours,
            site=world.elsewhere,
            starts_at=clock.now(),
        )
        with connection.cursor() as cursor:
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")


@pytest.mark.parametrize(
    "dates",
    [
        {"starts_at": clock.now() + timedelta(days=1)},
        {"ends_at": clock.now() - timedelta(days=1)},
    ],
)
def test_a_role_outside_its_dates_counts_for_nothing(world, dates):
    user = world.staff(Role.AUDITOR, **dates)
    assert api.load_actor(user).held == ()
    assert signed_in(user).get("/api/v1/audit-events").status_code == 403
