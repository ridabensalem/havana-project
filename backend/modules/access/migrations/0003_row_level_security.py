"""The second lock. The database decides which rows the app user may see.

modules/core/rls.py says who is asking. The owner, who runs migrations, is not limited.
"""

from django.conf import settings
from django.db import migrations
from psycopg import sql

POLICIES = """
-- A role can only point at a site of its own organisation.
ALTER TABLE access_roleassignment ADD CONSTRAINT site_in_organisation
  FOREIGN KEY (site_id, organisation_id) REFERENCES access_site (id, organisation_id);
ALTER TABLE access_auditevent ADD CONSTRAINT audit_site_in_organisation
  FOREIGN KEY (site_id, organisation_id) REFERENCES access_site (id, organisation_id);

ALTER TABLE access_organisation ENABLE ROW LEVEL SECURITY;
CREATE POLICY own ON access_organisation FOR SELECT
  USING (id = ANY ((SELECT app_organisations())::uuid[]));
CREATE POLICY system ON access_organisation
  USING ((SELECT app_is_system())) WITH CHECK ((SELECT app_is_system()));

ALTER TABLE access_site ENABLE ROW LEVEL SECURITY;
CREATE POLICY own ON access_site FOR SELECT
  USING (id = ANY ((SELECT app_sites())::uuid[]));
CREATE POLICY system ON access_site
  USING ((SELECT app_is_system())) WITH CHECK ((SELECT app_is_system()));

ALTER TABLE access_roleassignment ENABLE ROW LEVEL SECURITY;
CREATE POLICY own ON access_roleassignment FOR SELECT
  USING (staff_id = (SELECT app_staff_id()));
CREATE POLICY site_manager ON access_roleassignment FOR SELECT
  USING (site_id = ANY ((SELECT app_sites_as('shelter_manager'))::uuid[]));
CREATE POLICY admin ON access_roleassignment FOR SELECT
  USING (organisation_id = ANY ((SELECT app_organisations_as('organisation_admin'))::uuid[]));
CREATE POLICY system ON access_roleassignment
  USING ((SELECT app_is_system())) WITH CHECK ((SELECT app_is_system()));

ALTER TABLE access_auditevent ENABLE ROW LEVEL SECURITY;
CREATE POLICY auditor ON access_auditevent FOR SELECT
  USING (organisation_id = ANY ((SELECT app_organisations_as('auditor'))::uuid[]));
CREATE POLICY own ON access_auditevent FOR INSERT WITH CHECK (
  staff_id = (SELECT app_staff_id())
  AND organisation_id = ANY ((SELECT app_organisations())::uuid[])
);
CREATE POLICY system ON access_auditevent FOR INSERT WITH CHECK ((SELECT app_is_system()));
"""


def create(apps, schema_editor):
    app = sql.Identifier(settings.DB_APP_USER)
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(POLICIES)
        cursor.execute(
            sql.SQL("REVOKE UPDATE, DELETE, TRUNCATE ON access_auditevent FROM {}").format(app)
        )


class Migration(migrations.Migration):
    dependencies = [
        ("access", "0002_roles_sites_audit"),
        ("core", "0002_who_is_asking"),
    ]
    operations = [migrations.RunPython(create)]
