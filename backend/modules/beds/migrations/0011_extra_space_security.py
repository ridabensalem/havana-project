"""The desk sees which extra beds are open. The system changes them for the manager."""

from django.db import migrations

MY_SITE = "site_id = ANY ((SELECT app_sites_as('intake_worker', 'shelter_manager'))::uuid[])"
POLICIES = [
    "ALTER TABLE beds_extraspace ENABLE ROW LEVEL SECURITY",
    f"CREATE POLICY staff_select ON beds_extraspace FOR SELECT USING ({MY_SITE})",
    (
        "CREATE POLICY system ON beds_extraspace "
        "USING ((SELECT app_is_system())) WITH CHECK ((SELECT app_is_system()))"
    ),
]


class Migration(migrations.Migration):
    dependencies = [("beds", "0010_cold_nights"), ("core", "0006_outbox_security")]
    operations = [migrations.RunSQL(POLICIES, migrations.RunSQL.noop)]
