"""The page of one person shows its last changes. An admin reads those lines and no others."""

from django.db import migrations

SQL = r"""
CREATE POLICY admin_accounts ON access_auditevent FOR SELECT USING (
    about_id IS NOT NULL
    AND (action IN ('account_made', 'account_ended', 'phone_removed') OR action LIKE 'role\_%')
    AND organisation_id = ANY ((SELECT app_organisations_as('organisation_admin'))::uuid[])
)
"""


class Migration(migrations.Migration):
    dependencies = [("access", "0007_admin_security")]
    operations = [
        migrations.RunSQL(SQL, "DROP POLICY admin_accounts ON access_auditevent"),
    ]
