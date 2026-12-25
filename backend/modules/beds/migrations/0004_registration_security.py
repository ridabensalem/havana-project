"""Intake may add guests at their own shelter. Consents follow the guest they belong to.

Merges and earlier names have no policy for staff at all: the system reads and writes them
after the code has checked who is asking.
"""

from django.db import migrations

NEW_TABLES = ("guests_consent", "guests_guestalias", "guests_merge")
MY_INTAKE_SITE = "site_id = ANY ((SELECT app_sites_as('intake_worker'))::uuid[])"
MY_ORGANISATION = (
    "organisation_id IN (SELECT organisation_id FROM access_site "
    "WHERE id = ANY ((SELECT app_sites_as('intake_worker'))::uuid[]))"
)
MY_GUEST = "guest_id IN (SELECT id FROM guests_guest)"


def policies():
    for table in NEW_TABLES:
        yield f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"
        yield (
            f"CREATE POLICY system ON {table} "
            "USING ((SELECT app_is_system())) WITH CHECK ((SELECT app_is_system()))"
        )
    yield f"CREATE POLICY staff_insert ON guests_guest FOR INSERT WITH CHECK ({MY_ORGANISATION})"
    yield (
        f"CREATE POLICY staff_insert ON beds_waitlistentry FOR INSERT WITH CHECK ({MY_INTAKE_SITE})"
    )
    yield f"CREATE POLICY staff_select ON guests_consent FOR SELECT USING ({MY_GUEST})"
    yield f"CREATE POLICY staff_insert ON guests_consent FOR INSERT WITH CHECK ({MY_GUEST})"


class Migration(migrations.Migration):
    dependencies = [("beds", "0003_bed_facts"), ("guests", "0002_registration")]
    operations = [migrations.RunSQL(list(policies()), migrations.RunSQL.noop)]
