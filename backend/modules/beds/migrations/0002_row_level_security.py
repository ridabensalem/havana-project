"""Beds, and the guests in them, are only for intake workers and managers of that site.

A subquery on another table follows the policies of that table too. So a bed is visible when
its room is, and a guest when one of their allocations or waiting list entries is.
"""

from django.db import migrations

TABLES = ("beds_room", "beds_bed", "beds_allocation", "beds_waitlistentry")
GUEST_TABLES = {"guests_guest": "guest_id", "guests_household": "household_id"}

MY_SITE = "site_id = ANY ((SELECT app_sites_as('intake_worker', 'shelter_manager'))::uuid[])"
MY_ROOM = "room_id IN (SELECT id FROM beds_room)"
MY_BED = "bed_id IN (SELECT id FROM beds_bed)"


def policies():
    for table in (*TABLES, *GUEST_TABLES):
        yield f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"
        yield (
            f"CREATE POLICY system ON {table} "
            "USING ((SELECT app_is_system())) WITH CHECK ((SELECT app_is_system()))"
        )
    yield f"CREATE POLICY staff ON beds_room FOR SELECT USING ({MY_SITE})"
    for command in ("SELECT", "UPDATE"):
        yield f"CREATE POLICY staff_{command} ON beds_bed FOR {command} USING ({MY_ROOM})"
        yield f"CREATE POLICY staff_{command} ON beds_allocation FOR {command} USING ({MY_BED})"
        yield (
            f"CREATE POLICY staff_{command} ON beds_waitlistentry FOR {command} USING ({MY_SITE})"
        )
        for table, column in GUEST_TABLES.items():
            yield (
                f"CREATE POLICY staff_{command} ON {table} FOR {command} USING ("
                f"EXISTS (SELECT 1 FROM beds_waitlistentry w WHERE w.{column} = {table}.id) "
                f"OR EXISTS (SELECT 1 FROM beds_allocation a WHERE a.{column} = {table}.id))"
            )
    yield f"CREATE POLICY staff_insert ON beds_allocation FOR INSERT WITH CHECK ({MY_BED})"


class Migration(migrations.Migration):
    dependencies = [("beds", "0001_initial"), ("core", "0004_answered_requests_security")]
    operations = [migrations.RunSQL(list(policies()), migrations.RunSQL.noop)]
