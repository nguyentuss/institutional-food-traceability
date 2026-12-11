"""Six-state provenance machine (research §17)."""

from kitchentrace.core.enums import Provenance

P = Provenance

REQUIRED_FIELDS = {
    P.CONFIRMED: ["author", "event_time", "entry_time", "artifact_ref"],
    P.PROBABLE: ["basis", "corroborator"],
    P.UNCERTAIN: ["note", "accepted_by"],
    P.MISSING: ["marker"],
    P.CONFLICTING: ["value_a", "value_b", "resolution_state"],
    P.OUTDATED: ["superseded_by"],
}

# allowed transitions (None = creation)
ALLOWED = {
    None: [P.CONFIRMED, P.PROBABLE, P.UNCERTAIN, P.MISSING, P.CONFLICTING],
    P.MISSING: [P.PROBABLE, P.CONFIRMED, P.CONFLICTING],
    P.PROBABLE: [P.CONFIRMED, P.UNCERTAIN, P.CONFLICTING, P.OUTDATED],
    P.UNCERTAIN: [P.PROBABLE, P.CONFIRMED, P.CONFLICTING, P.OUTDATED],
    P.CONFIRMED: [P.CONFLICTING, P.OUTDATED],
    P.CONFLICTING: [P.CONFIRMED, P.PROBABLE, P.OUTDATED],
    P.OUTDATED: [],
}

# provenance values that count as a gap, and the subset that stays unknown
GAP_STATES = (P.MISSING, P.UNCERTAIN, P.CONFLICTING)
UNKNOWN_STATES = (P.MISSING, P.CONFLICTING)


class ProvenanceError(ValueError):
    pass


def check_transition(frm, to, fields):
    if to not in Provenance.values:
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
