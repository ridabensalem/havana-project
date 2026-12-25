from django.db import migrations

# A plan has no guest data. All staff of the organisation may know that the night is cold.
POLICIES = """
ALTER TABLE outreach_coldplan ENABLE ROW LEVEL SECURITY;
CREATE POLICY own ON outreach_coldplan FOR SELECT
  USING (organisation_id = ANY ((SELECT app_organisations())::uuid[]));
CREATE POLICY system ON outreach_coldplan
  USING ((SELECT app_is_system())) WITH CHECK ((SELECT app_is_system()));
"""


class Migration(migrations.Migration):
    dependencies = [("outreach", "0001_cold_plan"), ("core", "0006_outbox_security")]
    operations = [migrations.RunSQL(POLICIES, migrations.RunSQL.noop)]
