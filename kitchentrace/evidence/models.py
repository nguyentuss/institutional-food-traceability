from django.conf import settings
from django.db import models
from django.utils import timezone

from kitchentrace.accounts.models import Organization, OrgManager
from kitchentrace.core.literals import EVIDENCE_KINDS, PROVENANCE


class EvidenceItem(models.Model):
    objects = OrgManager()
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="evidence")
    source = models.CharField(max_length=200, default="")
    uploader = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    timestamp = models.DateTimeField(default=timezone.now)
    kind = models.CharField(max_length=20, choices=[(k, k) for k in EVIDENCE_KINDS])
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
    file = models.FileField(upload_to="evidence/", null=True, blank=True)
    note = models.TextField(blank=True)
    verification_status = models.CharField(
        max_length=20, choices=[(p, p) for p in PROVENANCE], default="UNCERTAIN"
    )
    supersedes = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="superseded_by"
    )


class AuditEntry(models.Model):
    objects = OrgManager()
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="audit")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    action = models.CharField(max_length=300)
    timestamp = models.DateTimeField(default=timezone.now)
    object_type = models.CharField(max_length=100)
    object_id = models.CharField(max_length=100)
    detail = models.TextField(blank=True)
    incident = models.ForeignKey(
        "incidents.Incident",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_entries",
    )

    class Meta:
        ordering = ["timestamp"]
