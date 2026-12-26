"""Who is kept apart from whom is for the system only. Staff have no policy at all."""

from django.db import migrations

POLICIES = [
    "ALTER TABLE guests_keptapart ENABLE ROW LEVEL SECURITY",
    (
        "CREATE POLICY system ON guests_keptapart "
        "USING ((SELECT app_is_system())) WITH CHECK ((SELECT app_is_system()))"
    ),
]


class Migration(migrations.Migration):
    dependencies = [("beds", "0008_admin_security"), ("guests", "0006_kept_apart")]
    operations = [migrations.RunSQL(POLICIES, migrations.RunSQL.noop)]
