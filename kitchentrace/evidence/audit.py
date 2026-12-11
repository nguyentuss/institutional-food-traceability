"""The only code that creates an `AuditEntry`. Each entry holds the hash of the entry before it."""

import hashlib
import json
from datetime import UTC, datetime

from django.db import models, transaction
from django.utils import timezone

from kitchentrace.accounts.models import Organization, User
from kitchentrace.evidence.models import AuditEntry
from kitchentrace.incidents.models import Incident


def entry_hash_of(
    *,
    prev_hash: str,
    seq: int,
    org_id: int,
    actor_id: int | None,
    action: str,
    object_type: str,
    object_id: str,
    detail: str,
    incident_id: int | None,
    timestamp: datetime,
) -> str:
    """SHA-256 of `prev_hash` and the canonical JSON of the entry. The timestamp is UTC text."""
    payload = json.dumps(
        {
            "seq": seq,
            "org": org_id,
            "actor": actor_id,
            "action": action,
            "object_type": object_type,
            "object_id": object_id,
            "detail": detail,
            "incident": incident_id,
            "timestamp": timestamp.astimezone(UTC).isoformat(timespec="microseconds"),
        },
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256((prev_hash + payload).encode("utf-8")).hexdigest()


class AuditLog:
    def __init__(self, *, org: Organization, actor: User | None) -> None:
        self.org = org
        self.actor = actor

    def record(
        self,
        action: str,
        obj: models.Model | None = None,
        *,
        detail: str = "",
        incident: Incident | None = None,
    ) -> AuditEntry:
        """`object_type` is the model name in lower case."""
        with transaction.atomic():
            # The lock makes the two reads and the write one step for each organization.
            Organization.objects.select_for_update().get(pk=self.org.pk)
            last = AuditEntry.objects.filter(org=self.org).order_by("-seq").first()
            entry = AuditEntry(
                org=self.org,
                seq=last.seq + 1 if last else 1,
                prev_hash=last.entry_hash if last else "",
                actor=self.actor,
                action=action,
                timestamp=timezone.now(),
                object_type=(obj._meta.model_name or "") if obj is not None else "",
                object_id=str(obj.pk) if obj is not None else "",
                detail=detail,
                incident=incident,
            )
            entry.entry_hash = entry_hash_of(
                prev_hash=entry.prev_hash,
                seq=entry.seq,
                org_id=entry.org_id,
                actor_id=entry.actor_id,
                action=entry.action,
                object_type=entry.object_type,
                object_id=entry.object_id,
                detail=entry.detail,
                incident_id=entry.incident_id,
                timestamp=entry.timestamp,
            )
            entry.save()
        return entry
