from django.db import migrations

POLICIES = """
ALTER TABLE core_answeredrequest ENABLE ROW LEVEL SECURITY;
CREATE POLICY own ON core_answeredrequest
  USING (staff_id = (SELECT app_staff_id())) WITH CHECK (staff_id = (SELECT app_staff_id()));
CREATE POLICY system ON core_answeredrequest
  USING ((SELECT app_is_system())) WITH CHECK ((SELECT app_is_system()));
"""


class Migration(migrations.Migration):
    dependencies = [("core", "0003_answered_requests")]
    operations = [migrations.RunSQL(POLICIES, migrations.RunSQL.noop)]
