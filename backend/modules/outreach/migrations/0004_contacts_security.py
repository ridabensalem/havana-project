"""An outreach worker sees the people whom their team met, drives or whom they wrote down.

The desk sees only the requests to its own shelter, which hold all it needs. A policy never
looks at a table whose policy looks back, because PostgreSQL refuses such a circle.
"""

from django.db import migrations

TABLES = ("team", "teammember", "contact", "syncaction", "bedask")
MY_ORGANISATION = "organisation_id = ANY ((SELECT app_organisations_as('outreach_worker'))::uuid[])"
ME = "(SELECT app_staff_id())"
MY_TEAM = "(SELECT team_id FROM outreach_teammember)"  # Its own policy leaves only mine.
OURS = (
    f"{MY_ORGANISATION} AND (made_by = {ME} OR team_id IN {MY_TEAM} OR ride_with_id IN {MY_TEAM})"
)
OUR_CONTACT = "contact_id IN (SELECT id FROM outreach_contact)"
MY_SITE = "site_id = ANY ((SELECT app_sites_as('intake_worker', 'shelter_manager'))::uuid[])"


def policies():
    for name in TABLES:
        table = f"outreach_{name}"
        yield f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"
        yield (
            f"CREATE POLICY system ON {table} "
            "USING ((SELECT app_is_system())) WITH CHECK ((SELECT app_is_system()))"
        )
    yield f"CREATE POLICY own ON outreach_team FOR SELECT USING ({MY_ORGANISATION})"
    yield f"CREATE POLICY own ON outreach_teammember FOR SELECT USING (staff_id = {ME})"
    yield f"CREATE POLICY team_select ON outreach_contact FOR SELECT USING ({OURS})"
    yield f"CREATE POLICY team_update ON outreach_contact FOR UPDATE USING ({OURS})"
    yield (
        "CREATE POLICY team_insert ON outreach_contact FOR INSERT WITH CHECK "
        f"({MY_ORGANISATION} AND made_by = {ME} AND (team_id IS NULL OR team_id IN {MY_TEAM}))"
    )
    yield f"CREATE POLICY team_select ON outreach_syncaction FOR SELECT USING ({OUR_CONTACT})"
    yield f"CREATE POLICY team_update ON outreach_syncaction FOR UPDATE USING ({OUR_CONTACT})"
    yield (
        "CREATE POLICY team_insert ON outreach_syncaction FOR INSERT WITH CHECK "
        f"(staff_id = {ME} AND {OUR_CONTACT})"
    )
    yield f"CREATE POLICY desk_select ON outreach_bedask FOR SELECT USING ({MY_SITE})"
    yield f"CREATE POLICY desk_update ON outreach_bedask FOR UPDATE USING ({MY_SITE})"


class Migration(migrations.Migration):
    dependencies = [("outreach", "0003_contacts_and_sync"), ("core", "0006_outbox_security")]
    operations = [migrations.RunSQL(list(policies()), migrations.RunSQL.noop)]
