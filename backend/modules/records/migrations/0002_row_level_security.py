"""Only an admin reads and changes how long records are kept."""

from django.db import migrations

MINE = "organisation_id = ANY ((SELECT app_organisations_as('organisation_admin'))::uuid[])"
SQL = [
    "ALTER TABLE records_keepingrules ENABLE ROW LEVEL SECURITY",
    "CREATE POLICY system ON records_keepingrules "
    "USING ((SELECT app_is_system())) WITH CHECK ((SELECT app_is_system()))",
    f"CREATE POLICY admin ON records_keepingrules USING ({MINE}) WITH CHECK ({MINE})",
]


class Migration(migrations.Migration):
    dependencies = [("records", "0001_initial"), ("access", "0007_admin_security")]
    operations = [migrations.RunSQL(SQL, migrations.RunSQL.noop)]
