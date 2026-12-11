"""Six-state provenance machine (research §17)."""

from kitchentrace.core.literals import PROVENANCE

REQUIRED_FIELDS = {
    "CONFIRMED": ["author", "event_time", "entry_time", "artifact_ref"],
    "PROBABLE": ["basis", "corroborator"],
    "UNCERTAIN": ["note", "accepted_by"],
    "MISSING": ["marker"],
    "CONFLICTING": ["value_a", "value_b", "resolution_state"],
    "OUTDATED": ["superseded_by"],
}

# allowed transitions (None = creation)
ALLOWED = {
    None: ["CONFIRMED", "PROBABLE", "UNCERTAIN", "MISSING", "CONFLICTING"],
    "MISSING": ["PROBABLE", "CONFIRMED", "CONFLICTING"],
    "PROBABLE": ["CONFIRMED", "UNCERTAIN", "CONFLICTING", "OUTDATED"],
    "UNCERTAIN": ["PROBABLE", "CONFIRMED", "CONFLICTING", "OUTDATED"],
    "CONFIRMED": ["CONFLICTING", "OUTDATED"],
    "CONFLICTING": ["CONFIRMED", "PROBABLE", "OUTDATED"],
    "OUTDATED": [],
}


class ProvenanceError(ValueError):
    pass


def check_transition(frm, to, fields):
    if to not in PROVENANCE:
        raise ProvenanceError(f"unknown state {to}")
    if to not in ALLOWED.get(frm, []):
        raise ProvenanceError(f"illegal transition {frm} -> {to}")
    missing = [f for f in REQUIRED_FIELDS[to] if not fields.get(f)]
    if missing:
        raise ProvenanceError(f"{to} requires fields: {missing}")
    return True


def confirmed_fields(user, artifact="logbook"):
    from django.utils import timezone

    now = timezone.now()
    return {"author": str(user), "event_time": now, "entry_time": now, "artifact_ref": artifact}
