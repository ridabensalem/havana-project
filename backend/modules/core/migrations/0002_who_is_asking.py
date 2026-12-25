"""Functions that read who is asking. Row-level security policies use them.

modules/core/rls.py sets the values. An empty value gives an empty answer, so no rows.
"""

from django.db import migrations

FUNCTIONS = """
CREATE FUNCTION app_staff_id() RETURNS uuid LANGUAGE sql STABLE AS $$
  SELECT NULLIF(current_setting('app.staff_id', true), '')::uuid
$$;

CREATE FUNCTION app_is_system() RETURNS boolean LANGUAGE sql STABLE AS $$
  SELECT COALESCE(current_setting('app.system', true), '') = 'on'
$$;

CREATE FUNCTION app_organisations() RETURNS uuid[] LANGUAGE sql STABLE AS $$
  SELECT COALESCE(NULLIF(current_setting('app.organisations', true), '')::uuid[], '{}')
$$;

CREATE FUNCTION app_sites() RETURNS uuid[] LANGUAGE sql STABLE AS $$
  SELECT COALESCE(NULLIF(current_setting('app.sites', true), '')::uuid[], '{}')
$$;

-- Sites where the person has one of these roles.
CREATE FUNCTION app_sites_as(VARIADIC wanted text[]) RETURNS uuid[] LANGUAGE sql STABLE AS $$
  SELECT COALESCE(array_agg(site::uuid), '{}')
  FROM unnest(wanted) AS role,
    jsonb_array_elements_text(
      NULLIF(current_setting('app.roles', true), '')::jsonb #> ARRAY[role, 'sites']
    ) AS site
$$;

-- Organisations where the person has one of these roles for the whole organisation.
CREATE FUNCTION app_organisations_as(VARIADIC wanted text[]) RETURNS uuid[]
LANGUAGE sql STABLE AS $$
  SELECT COALESCE(array_agg(organisation::uuid), '{}')
  FROM unnest(wanted) AS role,
    jsonb_array_elements_text(
      NULLIF(current_setting('app.roles', true), '')::jsonb #> ARRAY[role, 'organisations']
    ) AS organisation
$$;
"""

UNDO = """
DROP FUNCTION app_organisations_as(text[]);
DROP FUNCTION app_sites_as(text[]);
DROP FUNCTION app_sites();
DROP FUNCTION app_organisations();
DROP FUNCTION app_is_system();
DROP FUNCTION app_staff_id();
"""


class Migration(migrations.Migration):
    dependencies = [("core", "0001_app_user_rights")]
    operations = [migrations.RunSQL(FUNCTIONS, UNDO)]
