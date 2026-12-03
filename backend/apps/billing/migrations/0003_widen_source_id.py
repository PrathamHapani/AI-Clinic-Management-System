from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("billing", "0002_billing_rls")]

    operations = [
        migrations.AlterField(
            model_name="invoiceitem",
            name="source_id",
            field=models.CharField(blank=True, max_length=128),
        ),
    ]
