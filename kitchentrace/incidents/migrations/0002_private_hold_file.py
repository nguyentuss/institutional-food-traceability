from django.db import migrations, models

import kitchentrace.evidence.storage


class Migration(migrations.Migration):
    dependencies = [("incidents", "0001_initial")]

    operations = [
        migrations.RenameField(model_name="holdaction", old_name="evidence", new_name="evidence_file"),
        migrations.AlterField(
            model_name="holdaction",
            name="evidence_file",
            field=models.FileField(
                blank=True,
                null=True,
                storage=kitchentrace.evidence.storage.private_storage,
                upload_to=kitchentrace.evidence.storage.evidence_path,
            ),
        ),
    ]
