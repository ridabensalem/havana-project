"""The simple receipts of step 12 were demo rows. The demo data brings them back as real gifts."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("donations", "0002_row_level_security")]
    operations = [migrations.DeleteModel("Receipt")]
