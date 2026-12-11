"""Incident state guards + evidence preconditions + notification gates."""

from kitchentrace.core.enums import Audience, EvidenceKind, IncidentState

GRAPH = {
    IncidentState.REPORTED: [IncidentState.UNDER_INVESTIGATION, IncidentState.FALSE_ALARM],
    IncidentState.UNDER_INVESTIGATION: [IncidentState.CONTAINED, IncidentState.FALSE_ALARM],
    IncidentState.CONTAINED: [IncidentState.RESOLVED],
    IncidentState.RESOLVED: [IncidentState.DOCUMENTED],
    IncidentState.DOCUMENTED: [],
    IncidentState.FALSE_ALARM: [],
}

# external audiences blocked from REPORTED (cucumber guard)
EXTERNAL = {Audience.SUPPLIER, Audience.AUTHORITY, Audience.GROUP_REPS, Audience.SITE}


class TransitionError(ValueError):
    pass


def check_transition(incident, to_state):
    frm = incident.state
    if to_state not in GRAPH.get(frm, []):
        raise TransitionError(f"illegal {frm} -> {to_state}")
    if to_state == IncidentState.UNDER_INVESTIGATION:
        has_meals = incident.common_meals.exists() or bool(incident.common_meals_note)
        if not (incident.case_count and has_meals and incident.sample_status):
            raise TransitionError(
                "UNDER_INVESTIGATION requires case count + common session/meals + sample note (incl. explicit none)"
            )
    if to_state == IncidentState.CONTAINED:
        if not incident.holds.exists():
            raise TransitionError("CONTAINED requires computed exposure scope (at least one hold)")
    if to_state == IncidentState.RESOLVED:
        if not (incident.cause and incident.corrective_list):
            raise TransitionError("RESOLVED requires cause + corrective list")
        from kitchentrace.evidence.models import EvidenceItem

        if not EvidenceItem.objects.filter(
            org=incident.org, incident=incident, kind=EvidenceKind.LAB
        ).exists():
            raise TransitionError("RESOLVED requires lab/result docs")
    if to_state == IncidentState.DOCUMENTED:
        missing = dossier_gaps(incident)
        if missing:
            raise TransitionError(f"DOCUMENTED blocked, missing: {missing}")
    if to_state == IncidentState.FALSE_ALARM and not incident.false_alarm_reason:
        raise TransitionError("FALSE_ALARM requires reason")
    return True


def dossier_gaps(incident):
    from kitchentrace.evidence.models import EvidenceItem

    gaps = []
    if not incident.cause:
        gaps.append("cause")
    if not incident.corrective_list:
        gaps.append("corrective_list")
    if not EvidenceItem.objects.filter(org=incident.org, incident=incident).exists():
        gaps.append("evidence")
    if not incident.notifications.exists():
        gaps.append("notifications")
    return gaps


def check_notify(incident, audience):
    """External notification from REPORTED is rejected by construction."""
    if incident.state == IncidentState.REPORTED and audience in EXTERNAL:
        raise TransitionError(
            f"external notify to {audience} blocked from REPORTED (verification gate)"
        )
    if incident.state == IncidentState.REPORTED and audience == Audience.AUTHORITY:
        raise TransitionError("authority notify blocked from REPORTED")
    return True


def apply_transition(incident, to_state, actor=None):
    from kitchentrace.evidence.models import AuditEntry

    check_transition(incident, to_state)
    frm = incident.state
    incident.state = to_state
    incident.save(update_fields=["state"])
    AuditEntry.objects.create(
        org=incident.org,
        actor=actor,
        action=f"incident {frm}->{to_state}",
        object_type="incident",
        object_id=str(incident.pk),
        detail=incident.title,
        incident=incident,
    )
    return incident
