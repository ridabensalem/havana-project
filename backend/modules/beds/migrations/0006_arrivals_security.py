"""Steps are for intake workers and managers of that site, like the beds."""

from django.db import migrations

MY_SITE = "site_id = ANY ((SELECT app_sites_as('intake_worker', 'shelter_manager'))::uuid[])"
SQL = [
    "ALTER TABLE beds_checklist ENABLE ROW LEVEL SECURITY",
    "CREATE POLICY system ON beds_checklist "
    "USING ((SELECT app_is_system())) WITH CHECK ((SELECT app_is_system()))",
    f"CREATE POLICY staff ON beds_checklist USING ({MY_SITE}) WITH CHECK ({MY_SITE})",
]


class Migration(migrations.Migration):
    dependencies = [("beds", "0005_arrivals")]
    operations = [migrations.RunSQL(SQL, migrations.RunSQL.noop)]
