"""The second lock for cases.

The two functions run as the owner of the tables, so that a policy can ask who is in a team
without asking the policy of the team table again. They answer only about the person asking.
"""

from django.conf import settings
from django.db import migrations
from psycopg import sql

FUNCTIONS = """
CREATE FUNCTION app_team_cases() RETURNS uuid[]
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
  SELECT COALESCE(array_agg(c.id), '{}')
  FROM cases_teammember m JOIN cases_case c ON c.id = m.case_id
  WHERE m.staff_id = app_staff_id() AND m.ended_at IS NULL
    AND c.site_id = ANY (app_sites_as('case_worker'))
$$;

-- The cases of my teams, and those I opened with a reason less than one hour ago.
CREATE FUNCTION app_readable_cases() RETURNS uuid[]
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
  SELECT app_team_cases() || COALESCE(array_agg(e.case_id), '{}')
  FROM cases_emergencyaccess e
  WHERE e.staff_id = app_staff_id() AND e.starts_at <= app_now() AND e.ends_at > app_now()
    AND e.site_id = ANY (app_sites_as('case_worker'))
$$;

CREATE FUNCTION app_readable_case_guests() RETURNS uuid[]
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
  SELECT COALESCE(array_agg(guest_id), '{}') FROM cases_case
  WHERE id = ANY (app_readable_cases())
$$;
"""

READ = "case_id = ANY ((SELECT app_readable_cases())::uuid[])"
TEAM = "case_id = ANY ((SELECT app_team_cases())::uuid[])"
ME = "staff_id = (SELECT app_staff_id())"
# Papers and referrals are not part of the hour with a reason.
READABLE = ("teammember", "goal", "task", "note", "noteversion")
TEAM_ONLY = ("referral", "paper")
OPENED = "'case_opened', 'case_opened_with_reason', 'guest_viewed', 'guest_completed'"


def policies():
    for name in (*READABLE, *TEAM_ONLY, "case", "emergencyaccess", "noticeseen"):
        yield f"ALTER TABLE cases_{name} ENABLE ROW LEVEL SECURITY"
        yield (
            f"CREATE POLICY system ON cases_{name} "
            "USING ((SELECT app_is_system())) WITH CHECK ((SELECT app_is_system()))"
        )
    for name in READABLE:
        yield f"CREATE POLICY reader ON cases_{name} FOR SELECT USING ({READ})"
    for name in (*READABLE, *TEAM_ONLY):
        if name != "noteversion":
            yield f"CREATE POLICY team ON cases_{name} USING ({TEAM}) WITH CHECK ({TEAM})"
    yield f"CREATE POLICY team ON cases_noteversion FOR INSERT WITH CHECK ({TEAM})"
    yield (
        f"CREATE POLICY reader ON cases_case FOR SELECT USING ({READ.replace('case_id', 'id', 1)})"
    )
    mine = TEAM.replace("case_id", "id", 1)
    yield f"CREATE POLICY team ON cases_case FOR UPDATE USING ({mine}) WITH CHECK ({mine})"
    yield (
        "CREATE POLICY told ON cases_emergencyaccess FOR SELECT USING "
        f"({ME} OR {TEAM} "
        "OR site_id = ANY ((SELECT app_sites_as('shelter_manager'))::uuid[]))"
    )
    yield f"CREATE POLICY own ON cases_noticeseen USING ({ME}) WITH CHECK ({ME})"
    # "Who opened this record" on the case plan.
    yield (
        "CREATE POLICY case_reader ON access_auditevent FOR SELECT USING "
        f"(action IN ({OPENED}) "
        "AND guest_id = ANY ((SELECT app_readable_case_guests())::uuid[]))"
    )


def create(apps, schema_editor):
    app = sql.Identifier(settings.DB_APP_USER)
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(FUNCTIONS)
        for policy in policies():
            cursor.execute(policy)
        cursor.execute(sql.SQL("REVOKE UPDATE, TRUNCATE ON cases_noteversion FROM {}").format(app))


class Migration(migrations.Migration):
    dependencies = [
        ("cases", "0001_initial"),
        ("core", "0007_time_of_the_request"),
        ("access", "0003_row_level_security"),
    ]
    operations = [migrations.RunPython(create)]
