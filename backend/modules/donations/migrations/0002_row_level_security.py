"""Only the system reads and writes promises and receipts. Staff pages come in step 16."""

from django.db import migrations

TABLES = ("donations_pledge", "donations_receipt")


class Migration(migrations.Migration):
    dependencies = [
        ("donations", "0001_initial"),
        ("access", "0003_row_level_security"),
    ]
    operations = [
        migrations.RunSQL(
            f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY; "
            f"CREATE POLICY system ON {table} "
            "USING ((SELECT app_is_system())) WITH CHECK ((SELECT app_is_system()))",
            migrations.RunSQL.noop,
        )
        for table in TABLES
    ]
