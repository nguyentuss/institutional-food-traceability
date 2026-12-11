"""The incident report. `DossierBuilder` gathers the content once and gives it a digest."""

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime

from kitchentrace.evidence.models import AuditEntry, EvidenceItem
from kitchentrace.incidents.models import HoldAction, Incident, Notification
from kitchentrace.lineage.graph import NodeKind
from kitchentrace.lineage.presenters import HopRow, HopTable
from kitchentrace.lineage.service import TraceService


@dataclass(frozen=True)
class Dossier:
    incident: Incident
    hop_rows: list[HopRow]
    unresolved: list[HopRow]
    session_labels: list[str]
    hold_counts: dict[str, int]
    holds: list[HoldAction]
    notifications: list[Notification]
    evidence: list[EvidenceItem]
    audit: list[AuditEntry]
    digest: str  # SHA-256 of the canonical JSON of the fields above


def _when(value: datetime | None) -> str:
    return value.isoformat() if value else ""


class DossierBuilder:
    def __init__(self, incident: Incident):
        self.incident = incident

    def build(self) -> Dossier:
        incident = self.incident
        result = TraceService(incident.org).forward(list(incident.suspect_lots.all()))
        table = HopTable(result)
        rows = table.rows()
        unresolved = table.unresolved()
        session_labels = sorted(node.label for node in result.graph.nodes_of(NodeKind.SESSION))
        holds = list(incident.holds.order_by("pk"))
        hold_counts: dict[str, int] = {}
        for hold in holds:
            hold_counts[hold.state] = hold_counts.get(hold.state, 0) + 1
        notifications = list(incident.notifications.order_by("pk"))
        evidence = list(incident.evidence_items.order_by("pk"))
        audit = list(incident.audit_entries.order_by("seq", "pk"))
        digest = self._digest(
            rows, session_labels, hold_counts, holds, notifications, evidence, audit
        )
        return Dossier(
            incident=incident,
            hop_rows=rows,
            unresolved=unresolved,
            session_labels=session_labels,
            hold_counts=hold_counts,
            holds=holds,
            notifications=notifications,
            evidence=evidence,
            audit=audit,
            digest=digest,
        )

    def _digest(
        self,
        rows: list[HopRow],
        session_labels: list[str],
        hold_counts: dict[str, int],
        holds: list[HoldAction],
        notifications: list[Notification],
        evidence: list[EvidenceItem],
        audit: list[AuditEntry],
    ) -> str:
        """Ids, states, texts, and file hashes only. No render time."""
        incident = self.incident
        content = {
            "incident": {
                "id": incident.pk,
                "title": incident.title,
                "state": incident.state,
                "case_count": incident.case_count,
                "sample_status": incident.sample_status,
                "cause": incident.cause,
                "corrective_list": incident.corrective_list,
                "false_alarm_reason": incident.false_alarm_reason,
                "common_meals_note": incident.common_meals_note,
                "suspect_lots": sorted(incident.suspect_lots.values_list("pk", flat=True)),
                "common_sessions": sorted(incident.common_sessions.values_list("pk", flat=True)),
                "common_meals": sorted(incident.common_meals.values_list("pk", flat=True)),
            },
            "hops": [
                {**asdict(row), "kind": row.kind.value, "provenance": row.provenance.value}
                for row in rows
            ],
            "sessions": session_labels,
            "hold_counts": hold_counts,
            "holds": [
                {
                    "id": h.pk,
                    "state": h.state,
                    "scope": h.scope_label,
                    "deadline": _when(h.deadline),
                    "evidence_note": h.evidence_note,
                    "evidence_file": h.evidence_file.name if h.evidence_file else "",
                    "confirmed_at": _when(h.confirmed_at),
                }
                for h in holds
            ],
            "notifications": [
                {
                    "id": n.pk,
                    "audience": n.audience,
                    "subject": n.subject,
                    "body": n.body,
                    "state_at_send": n.state_at_send,
                    "sent_at": _when(n.sent_at),
                    "simulated_external": n.simulated_external,
                }
                for n in notifications
            ],
            "evidence": [
                {
                    "id": e.pk,
                    "kind": e.kind,
                    "source": e.source,
                    "note": e.note,
                    "provenance": e.provenance,
                    "timestamp": _when(e.timestamp),
                    "file_name": e.file_name,
                    "file_sha256": e.file_sha256,
                    "supersedes": e.supersedes_id,
                }
                for e in evidence
            ],
            "audit": [{"seq": a.seq, "entry_hash": a.entry_hash} for a in audit],
        }
        text = json.dumps(content, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        return hashlib.sha256(text.encode("utf-8")).hexdigest()
