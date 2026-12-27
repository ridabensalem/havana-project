"""A manager sees everyone who asked for a bed in their organisation, and the rides.

The forecast is for all staff, like the plan. Who was told is for the system, and so is every
change here. The numbers of a night are readable for managers, and nobody can change them.
"""

from django.db import migrations

# A manager has the role at a shelter, not for the organisation.
MANAGERS = (
    "organisation_id IN (SELECT organisation_id FROM access_site "
    "WHERE id = ANY ((SELECT app_sites_as('shelter_manager'))::uuid[]))"
)
OUTREACH = "organisation_id = ANY ((SELECT app_organisations_as('outreach_worker'))::uuid[])"
ME = "(SELECT app_staff_id())"
MY_TEAM = "(SELECT team_id FROM outreach_teammember)"
# What a phone wrote stays with its team, although managers now see some contacts.
OUR_CONTACT = (
    f"contact_id IN (SELECT id FROM outreach_contact WHERE {OUTREACH} AND "
    f"(made_by = {ME} OR team_id IN {MY_TEAM} OR ride_with_id IN {MY_TEAM}))"
)


def policies():
    for name in ("forecast", "alert", "trip", "nightresult"):
        table = f"outreach_{name}"
        yield f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"
        yield (
            f"CREATE POLICY system ON {table} "
            "USING ((SELECT app_is_system())) WITH CHECK ((SELECT app_is_system()))"
        )
    yield (
        "CREATE POLICY own ON outreach_forecast FOR SELECT "
        "USING (organisation_id = ANY ((SELECT app_organisations())::uuid[]))"
    )
    yield f"CREATE POLICY manager_select ON outreach_nightresult FOR SELECT USING ({MANAGERS})"
    yield f"CREATE POLICY manager_select ON outreach_team FOR SELECT USING ({MANAGERS})"
    yield (
        "CREATE POLICY manager_select ON outreach_trip FOR SELECT USING "
        f"(team_id IN (SELECT id FROM outreach_team WHERE {MANAGERS}))"
    )
    yield (
        "CREATE POLICY manager_select ON outreach_contact FOR SELECT "
        f"USING ({MANAGERS} AND wants_bed AND asked_at IS NOT NULL)"
    )
    yield (
        "CREATE POLICY manager_update ON outreach_contact FOR UPDATE "
        f"USING ({MANAGERS} AND wants_bed AND asked_at IS NOT NULL)"
    )
    for command in ("select", "update"):
        yield f"DROP POLICY team_{command} ON outreach_syncaction"
        yield (
            f"CREATE POLICY team_{command} ON outreach_syncaction FOR {command.upper()} "
            f"USING ({OUR_CONTACT})"
        )
    yield "DROP POLICY team_insert ON outreach_syncaction"
    yield (
        "CREATE POLICY team_insert ON outreach_syncaction FOR INSERT WITH CHECK "
        f"(staff_id = {ME} AND {OUR_CONTACT})"
    )


class Migration(migrations.Migration):
    dependencies = [("outreach", "0005_cold_nights"), ("core", "0006_outbox_security")]
    operations = [migrations.RunSQL(list(policies()), migrations.RunSQL.noop)]
