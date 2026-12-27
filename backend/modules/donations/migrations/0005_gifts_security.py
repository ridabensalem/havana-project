"""A manager reads the gifts of the organisation. Only the system writes them.

At the end of each transaction the database checks that the money adds up.
"""

from django.db import migrations

MINE = (
    "organisation_id IN (SELECT organisation_id FROM access_site "
    "WHERE id = ANY ((SELECT app_sites_as('shelter_manager'))::uuid[]))"
)
READ = {
    "receipt": MINE,
    "purchase": MINE,
    "share": "purchase_id IN (SELECT id FROM donations_purchase)",
}

ADDS_UP = """
CREATE SEQUENCE donations_receipt_number START 2052;

CREATE FUNCTION donations_check(purchase uuid, receipt text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  IF EXISTS (
    SELECT 1 FROM donations_purchase p WHERE p.id = purchase AND p.cents <>
      (SELECT COALESCE(SUM(s.cents), 0) FROM donations_share s WHERE s.purchase_id = p.id)
  ) OR EXISTS (
    SELECT 1 FROM donations_receipt r WHERE r.number = receipt AND COALESCE(r.cents, 0) <
      (SELECT COALESCE(SUM(s.cents), 0) FROM donations_share s WHERE s.receipt_id = r.number)
  ) THEN
    RAISE EXCEPTION 'The money of these gifts does not add up.';
  END IF;
END $$;

CREATE FUNCTION donations_share_changed() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  IF TG_OP <> 'INSERT' THEN
    PERFORM donations_check(OLD.purchase_id, OLD.receipt_id);
  END IF;
  IF TG_OP <> 'DELETE' THEN
    PERFORM donations_check(NEW.purchase_id, NEW.receipt_id);
  END IF;
  RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER adds_up AFTER INSERT OR UPDATE OR DELETE ON donations_share
DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION donations_share_changed();

CREATE FUNCTION donations_purchase_changed() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  PERFORM donations_check(NEW.id, NULL);
  RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER adds_up AFTER INSERT OR UPDATE ON donations_purchase
DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION donations_purchase_changed();

CREATE FUNCTION donations_receipt_changed() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  PERFORM donations_check(NULL, NEW.number);
  RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER adds_up AFTER UPDATE ON donations_receipt
DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION donations_receipt_changed();
"""
UNDO = """
DROP TRIGGER adds_up ON donations_share;
DROP TRIGGER adds_up ON donations_purchase;
DROP TRIGGER adds_up ON donations_receipt;
DROP FUNCTION donations_share_changed();
DROP FUNCTION donations_purchase_changed();
DROP FUNCTION donations_receipt_changed();
DROP FUNCTION donations_check(uuid, text);
DROP SEQUENCE donations_receipt_number;
"""


def rules():
    for name, mine in READ.items():
        yield (
            f"ALTER TABLE donations_{name} ENABLE ROW LEVEL SECURITY; "
            f"CREATE POLICY system ON donations_{name} "
            "USING ((SELECT app_is_system())) WITH CHECK ((SELECT app_is_system())); "
            f"CREATE POLICY manager ON donations_{name} FOR SELECT USING ({mine})"
        )


class Migration(migrations.Migration):
    dependencies = [("donations", "0004_gifts"), ("access", "0003_row_level_security")]
    operations = [
        *(migrations.RunSQL(rule, migrations.RunSQL.noop) for rule in rules()),
        migrations.RunSQL(ADDS_UP, UNDO),
    ]
