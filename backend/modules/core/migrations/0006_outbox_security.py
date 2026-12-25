from django.db import migrations

# Staff see the numbers of their own sites, because saving a row reads its new number.
POLICIES = """
ALTER TABLE core_outboxevent ENABLE ROW LEVEL SECURITY;
CREATE POLICY staff_select ON core_outboxevent FOR SELECT
  USING (site_id = ANY ((SELECT app_sites())::uuid[]));
CREATE POLICY staff_insert ON core_outboxevent FOR INSERT
  WITH CHECK (site_id = ANY ((SELECT app_sites())::uuid[]));
CREATE POLICY system ON core_outboxevent
  USING ((SELECT app_is_system())) WITH CHECK ((SELECT app_is_system()));
"""


class Migration(migrations.Migration):
    dependencies = [("core", "0005_outbox")]
    operations = [migrations.RunSQL(POLICIES, migrations.RunSQL.noop)]
