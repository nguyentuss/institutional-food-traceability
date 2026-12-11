from django.db import migrations, models

import kitchentrace.evidence.storage


class Migration(migrations.Migration):
    dependencies = [("operations", "0001_initial")]

    operations = [
        migrations.AlterField(
            model_name="deliveryline",
            name="photo",
            field=models.FileField(
                blank=True,
                null=True,
                storage=kitchentrace.evidence.storage.private_storage,
                upload_to=kitchentrace.evidence.storage.evidence_path,
            ),
        ),
    ]
