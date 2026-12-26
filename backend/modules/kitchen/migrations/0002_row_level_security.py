"""The kitchen of a shelter is for its kitchen lead and its manager.

Stock lines have no policy for changing them, and the app's database user loses the right to it,
so not even the system can. Only the demo reset removes them.
"""

from django.conf import settings
from django.db import migrations
from psycopg import sql

MY_SITE = "site_id = ANY ((SELECT app_sites_as('kitchen_lead', 'shelter_manager'))::uuid[])"
CHANGE = {
    "mealplan": ("SELECT", "INSERT", "UPDATE"),
    # Items are locked before their stock changes, and a lock counts as an update.
    "item": ("SELECT", "INSERT", "UPDATE"),
    "batch": ("SELECT", "INSERT"),
    "stockmovement": ("SELECT", "INSERT"),
}


def policies():
    for name, commands in CHANGE.items():
        table = f"kitchen_{name}"
        yield f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"
        yield (
            f"CREATE POLICY system ON {table} "
            "USING ((SELECT app_is_system())) WITH CHECK ((SELECT app_is_system()))"
        )
        for command in commands:
            rule = "WITH CHECK" if command == "INSERT" else "USING"
            yield f"CREATE POLICY staff_{command} ON {table} FOR {command} {rule} ({MY_SITE})"


def create(apps, schema_editor):
    app = sql.Identifier(settings.DB_APP_USER)
    with schema_editor.connection.cursor() as cursor:
        for policy in policies():
            cursor.execute(policy)
        cursor.execute(
            sql.SQL("REVOKE UPDATE, TRUNCATE ON kitchen_stockmovement FROM {}").format(app)
        )


class Migration(migrations.Migration):
    dependencies = [
        ("kitchen", "0001_initial"),
        ("core", "0004_answered_requests_security"),
        ("access", "0003_row_level_security"),
    ]
    operations = [migrations.RunPython(create)]
