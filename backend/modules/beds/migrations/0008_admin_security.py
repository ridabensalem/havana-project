"""Admins see and change rooms and beds, but never who has which bed.

Until now an allocation was visible to everyone who could see its bed. That is no longer
true, so the policies of allocations ask for the role themselves.
"""

from django.db import migrations

ADMIN = "site_id = ANY ((SELECT app_sites_as('organisation_admin'))::uuid[])"
ADMIN_ROOM = f"room_id IN (SELECT id FROM beds_room WHERE {ADMIN})"
BED_STAFF = (
    "bed_id IN (SELECT b.id FROM beds_bed b JOIN beds_room r ON r.id = b.room_id "
    "WHERE r.site_id = ANY ((SELECT app_sites_as('intake_worker', 'shelter_manager'))::uuid[]))"
)


def policies():
    yield "DROP POLICY staff_SELECT ON beds_allocation"
    yield "DROP POLICY staff_UPDATE ON beds_allocation"
    yield "DROP POLICY staff_insert ON beds_allocation"
    yield f"CREATE POLICY staff_select ON beds_allocation FOR SELECT USING ({BED_STAFF})"
    yield f"CREATE POLICY staff_update ON beds_allocation FOR UPDATE USING ({BED_STAFF})"
    yield f"CREATE POLICY staff_insert ON beds_allocation FOR INSERT WITH CHECK ({BED_STAFF})"

    yield f"CREATE POLICY admin_select ON beds_room FOR SELECT USING ({ADMIN})"
    yield f"CREATE POLICY admin_insert ON beds_room FOR INSERT WITH CHECK ({ADMIN})"
    yield f"CREATE POLICY admin_select ON beds_bed FOR SELECT USING ({ADMIN_ROOM})"
    yield f"CREATE POLICY admin_insert ON beds_bed FOR INSERT WITH CHECK ({ADMIN_ROOM})"
    yield f"CREATE POLICY admin_update ON beds_bed FOR UPDATE USING ({ADMIN_ROOM})"

    yield "ALTER TABLE beds_nightcount ENABLE ROW LEVEL SECURITY"
    yield (
        "CREATE POLICY system ON beds_nightcount "
        "USING ((SELECT app_is_system())) WITH CHECK ((SELECT app_is_system()))"
    )


class Migration(migrations.Migration):
    dependencies = [("beds", "0007_night_count")]
    operations = [migrations.RunSQL(list(policies()), migrations.RunSQL.noop)]
