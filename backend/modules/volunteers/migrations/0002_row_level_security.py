"""Shifts and their volunteers are for the manager of the shelter.

Visitors have no rights here. The system answers them, with public fields only. Not even a
manager reads the links. A protected shelter cannot have a shift.
"""

from django.db import migrations

MINE = "site_id = ANY ((SELECT app_sites_as('shelter_manager'))::uuid[])"
OPEN_SITE = (
    "EXISTS (SELECT 1 FROM access_site s WHERE s.id = volunteers_shift.site_id AND NOT s.protected)"
)
MY_SHIFT = (
    "EXISTS (SELECT 1 FROM volunteers_shift s WHERE s.id = volunteers_signup.shift_id AND s.{MINE})"
).replace("{MINE}", MINE)
RULES = {
    "shift": {"SELECT": MINE, "INSERT": f"{MINE} AND {OPEN_SITE}", "UPDATE": MINE},
    "signup": {"SELECT": MY_SHIFT, "UPDATE": MY_SHIFT},
    "volunteer": {
        "SELECT": "EXISTS (SELECT 1 FROM volunteers_signup g "
        "WHERE g.volunteer_id = volunteers_volunteer.id)"
    },
    "heldskill": dict.fromkeys(
        ("SELECT", "UPDATE"),
        "EXISTS (SELECT 1 FROM volunteers_signup g "
        "WHERE g.volunteer_id = volunteers_heldskill.volunteer_id)",
    ),
    "link": {},
}


def policies():
    for name, rules in RULES.items():
        table = f"volunteers_{name}"
        yield f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"
        yield (
            f"CREATE POLICY system ON {table} "
            "USING ((SELECT app_is_system())) WITH CHECK ((SELECT app_is_system()))"
        )
        for command, rule in rules.items():
            word = "WITH CHECK" if command == "INSERT" else "USING"
            yield f"CREATE POLICY staff_{command} ON {table} FOR {command} {word} ({rule})"


class Migration(migrations.Migration):
    dependencies = [
        ("volunteers", "0001_initial"),
        ("access", "0003_row_level_security"),
    ]
    operations = [migrations.RunSQL(policy, migrations.RunSQL.noop) for policy in policies()]
