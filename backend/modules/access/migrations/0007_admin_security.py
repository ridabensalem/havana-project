"""Admins write roles and shelters of their own organisation. Everything else stays shut."""

from django.db import migrations

MY_ORGANISATION = (
    "organisation_id = ANY ((SELECT app_organisations_as('organisation_admin'))::uuid[])"
)
MANAGED = "site_id = ANY ((SELECT app_sites_as('shelter_manager'))::uuid[])"
SQL = [
    "CREATE POLICY admin_insert ON access_roleassignment FOR INSERT "
    f"WITH CHECK ({MY_ORGANISATION})",
    f"CREATE POLICY admin_update ON access_roleassignment FOR UPDATE USING ({MY_ORGANISATION}) "
    f"WITH CHECK ({MY_ORGANISATION})",
    f"CREATE POLICY admin_insert ON access_site FOR INSERT WITH CHECK ({MY_ORGANISATION})",
    "ALTER TABLE access_phonenotice ENABLE ROW LEVEL SECURITY",
    "CREATE POLICY system ON access_phonenotice "
    "USING ((SELECT app_is_system())) WITH CHECK ((SELECT app_is_system()))",
    f"CREATE POLICY manager_select ON access_phonenotice FOR SELECT USING ({MANAGED})",
    f"CREATE POLICY manager_update ON access_phonenotice FOR UPDATE USING ({MANAGED}) "
    f"WITH CHECK ({MANAGED})",
]


class Migration(migrations.Migration):
    dependencies = [("access", "0006_admin_area")]
    operations = [migrations.RunSQL(SQL, migrations.RunSQL.noop)]
