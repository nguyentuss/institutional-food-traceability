"""The only code that creates an `AuditEntry`."""

from django.db import models

from kitchentrace.evidence.models import AuditEntry


class AuditLog:
    def __init__(self, *, org, actor):
        self.org = org
        self.actor = actor

    def record(
        self, action: str, obj: models.Model | None = None, *, detail: str = "", incident=None
    ) -> AuditEntry:
        """`object_type` is the model name in lower case."""
        return AuditEntry.objects.create(
            org=self.org,
            actor=self.actor,
            action=action,
            object_type=obj._meta.model_name if obj is not None else "",
            object_id=str(obj.pk) if obj is not None else "",
            detail=detail,
            incident=incident,
        )
