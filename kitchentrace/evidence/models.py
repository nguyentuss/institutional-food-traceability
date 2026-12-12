from collections.abc import Iterable
from typing import Any, NoReturn

from django.conf import settings
from django.db import models
from django.utils import timezone

from kitchentrace.core.enums import EvidenceKind, Provenance
from kitchentrace.core.models import TenantModel, TenantQuerySet
from kitchentrace.evidence.storage import evidence_path, private_storage


class EvidenceItem(TenantModel):
    source = models.CharField(max_length=200, default="")
    uploader = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    timestamp = models.DateTimeField(default=timezone.now)
    kind = models.CharField(max_length=20, choices=EvidenceKind.choices)
    delivery = models.ForeignKey(
        "operations.Delivery", on_delete=models.SET_NULL, null=True, blank=True
    )
    batch = models.ForeignKey(
        "operations.PreparationBatch", on_delete=models.SET_NULL, null=True, blank=True
    )
    sample = models.ForeignKey(
        "operations.RetainedSample", on_delete=models.SET_NULL, null=True, blank=True
    )
    incident = models.ForeignKey(
        "incidents.Incident",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="evidence_items",
    )
    hold = models.ForeignKey(
        "incidents.HoldAction", on_delete=models.SET_NULL, null=True, blank=True
    )
    file = models.FileField(upload_to=evidence_path, storage=private_storage, null=True, blank=True)
    file_name = models.CharField(max_length=255, blank=True)
    file_sha256 = models.CharField(max_length=64, blank=True)
    note = models.TextField(blank=True)
    provenance = models.CharField(
        max_length=20, choices=Provenance.choices, default=Provenance.UNCERTAIN
    )
    supersedes = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="superseded_by"
    )

    def __str__(self) -> str:
        summary = self.note[:60] or self.file_name or self.source
        label = f"{self.get_kind_display()} #{self.pk}"
        return f"{label}: {summary}" if summary else label


class AuditQuerySet(TenantQuerySet):
    """An audit entry never changes after its write."""

    def update(self, **kwargs: Any) -> NoReturn:
        raise TypeError("An audit entry cannot be updated.")

    def delete(self) -> NoReturn:
        raise TypeError("An audit entry cannot be deleted.")

    def bulk_update(
        self, objs: Iterable[Any], fields: Iterable[str], batch_size: int | None = None
    ) -> NoReturn:
        raise TypeError("An audit entry cannot be updated.")


class AuditEntry(TenantModel):
    objects = AuditQuerySet.as_manager()  # type: ignore[misc]  # a manager override

    seq = models.PositiveBigIntegerField()  # counts from 1 inside one organization
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True
    )
    action = models.CharField(max_length=300)
    timestamp = models.DateTimeField(default=timezone.now)
    object_type = models.CharField(max_length=100)
    object_id = models.CharField(max_length=100)
    detail = models.TextField(blank=True)
    incident = models.ForeignKey(
        "incidents.Incident",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="audit_entries",
    )
    prev_hash = models.CharField(max_length=64, blank=True)
    entry_hash = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ["timestamp", "id"]
        constraints = [models.UniqueConstraint(fields=["org", "seq"], name="audit_org_seq_unique")]

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            raise TypeError("An audit entry cannot be updated.")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> NoReturn:
        raise TypeError("An audit entry cannot be deleted.")
