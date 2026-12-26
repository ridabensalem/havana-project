"""Policies with an end time ask the same clock as the code. See modules/core/rls.py."""

from django.db import migrations

CREATE = """
CREATE FUNCTION app_now() RETURNS timestamptz LANGUAGE sql STABLE AS $$
  SELECT NULLIF(current_setting('app.now', true), '')::timestamptz
$$
"""


class Migration(migrations.Migration):
    dependencies = [("core", "0006_outbox_security")]
    operations = [migrations.RunSQL(CREATE, "DROP FUNCTION app_now()")]
