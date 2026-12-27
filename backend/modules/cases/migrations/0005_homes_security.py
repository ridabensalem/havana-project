"""Homes are for the case workers of the organisation. Who applies is for the case team.

Nobody moves in without a yes from the landlord. The database checks that for everyone.
"""

from django.db import migrations

MINE = (
    "organisation_id IN (SELECT organisation_id FROM access_site "
    "WHERE id = ANY ((SELECT app_sites_as('case_worker'))::uuid[]))"
)
TEAM = "case_id = ANY ((SELECT app_team_cases())::uuid[])"
TEAM_ONLY = ("application", "tenancy", "renthelp", "followup")

ACCEPTED = """
CREATE FUNCTION cases_only_accepted() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM cases_application a
    WHERE a.id = NEW.application_id AND a.case_id = NEW.case_id AND a.home_id = NEW.home_id
      AND a.answer = 'yes' AND a.stopped_on IS NULL
  ) THEN
    RAISE EXCEPTION 'A tenancy needs an accepted application.';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER only_accepted BEFORE INSERT OR UPDATE ON cases_tenancy
FOR EACH ROW EXECUTE FUNCTION cases_only_accepted();

CREATE FUNCTION cases_stays_accepted() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  IF (NEW.answer <> 'yes' OR NEW.stopped_on IS NOT NULL
      OR NEW.case_id <> OLD.case_id OR NEW.home_id <> OLD.home_id)
    AND EXISTS (SELECT 1 FROM cases_tenancy t WHERE t.application_id = NEW.id)
  THEN
    RAISE EXCEPTION 'Someone moved in, so this application stays accepted.';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER stays_accepted BEFORE UPDATE ON cases_application
FOR EACH ROW EXECUTE FUNCTION cases_stays_accepted();
"""
UNDO = """
DROP TRIGGER only_accepted ON cases_tenancy;
DROP TRIGGER stays_accepted ON cases_application;
DROP FUNCTION cases_only_accepted();
DROP FUNCTION cases_stays_accepted();
"""


def rules():
    for name in ("home", *TEAM_ONLY):
        yield (
            f"ALTER TABLE cases_{name} ENABLE ROW LEVEL SECURITY; "
            f"CREATE POLICY system ON cases_{name} "
            "USING ((SELECT app_is_system())) WITH CHECK ((SELECT app_is_system()))"
        )
        mine = MINE if name == "home" else TEAM
        yield f"CREATE POLICY mine ON cases_{name} USING ({mine}) WITH CHECK ({mine})"


class Migration(migrations.Migration):
    dependencies = [("cases", "0004_homes"), ("access", "0003_row_level_security")]
    operations = [
        *(migrations.RunSQL(rule, migrations.RunSQL.noop) for rule in rules()),
        migrations.RunSQL(ACCEPTED, UNDO),
    ]
