import hashlib
import json
from datetime import UTC

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

import kitchentrace.evidence.storage


def fill_chain(apps, schema_editor):
    """Gives each present entry a `seq` and the hashes, in the order `timestamp`, `id`.
    The formula is a copy of `entry_hash_of`, so that a later change of the code cannot alter it."""
    AuditEntry = apps.get_model("evidence", "AuditEntry")
    for org_id in AuditEntry.objects.order_by().values_list("org_id", flat=True).distinct():
        prev_hash = ""
        entries = AuditEntry.objects.filter(org_id=org_id).order_by("timestamp", "id")
        for seq, entry in enumerate(entries, start=1):
            payload = json.dumps(
                {
                    "seq": seq,
                    "org": entry.org_id,
                    "actor": entry.actor_id,
                    "action": entry.action,
                    "object_type": entry.object_type,
                    "object_id": entry.object_id,
                    "detail": entry.detail,
                    "incident": entry.incident_id,
                    "timestamp": entry.timestamp.astimezone(UTC).isoformat(timespec="microseconds"),
                },
                sort_keys=True,
                ensure_ascii=False,
                separators=(",", ":"),
            )
            entry_hash = hashlib.sha256((prev_hash + payload).encode("utf-8")).hexdigest()
            AuditEntry.objects.filter(pk=entry.pk).update(
                seq=seq, prev_hash=prev_hash, entry_hash=entry_hash
            )
            prev_hash = entry_hash


class Migration(migrations.Migration):
    dependencies = [
        ("evidence", "0001_initial"),
        ("accounts", "0001_initial"),
        ("incidents", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterModelOptions(name="auditentry", options={"ordering": ["timestamp", "id"]}),
        migrations.AddField(
            model_name="auditentry",
            name="seq",
            field=models.PositiveBigIntegerField(null=True),
        ),
        migrations.AddField(
            model_name="auditentry",
            name="prev_hash",
            field=models.CharField(blank=True, max_length=64),
        ),
        migrations.AddField(
            model_name="auditentry",
            name="entry_hash",
            field=models.CharField(blank=True, max_length=64),
        ),
        migrations.AlterField(
            model_name="auditentry",
            name="actor",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AlterField(
            model_name="auditentry",
            name="incident",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="audit_entries",
                to="incidents.incident",
            ),
        ),
        migrations.RunPython(fill_chain, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="auditentry",
            name="seq",
            field=models.PositiveBigIntegerField(),
        ),
        migrations.AddConstraint(
            model_name="auditentry",
            constraint=models.UniqueConstraint(fields=("org", "seq"), name="audit_org_seq_unique"),
        ),
        migrations.AddField(
            model_name="evidenceitem",
            name="file_name",
            field=models.CharField(blank=True, max_length=255),
        ),
        migrations.AddField(
            model_name="evidenceitem",
            name="file_sha256",
            field=models.CharField(blank=True, max_length=64),
        ),
        migrations.AlterField(
            model_name="evidenceitem",
            name="file",
            field=models.FileField(
                blank=True,
                null=True,
                storage=kitchentrace.evidence.storage.private_storage,
                upload_to=kitchentrace.evidence.storage.evidence_path,
            ),
        ),
    ]
