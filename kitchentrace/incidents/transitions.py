"""Incident state guards + evidence preconditions + notification gates."""

GRAPH = {
    "REPORTED": ["UNDER_INVESTIGATION", "FALSE_ALARM"],
    "UNDER_INVESTIGATION": ["CONTAINED", "FALSE_ALARM"],
    "CONTAINED": ["RESOLVED"],
    "RESOLVED": ["DOCUMENTED"],
    "DOCUMENTED": [],
    "FALSE_ALARM": [],
}

# external audiences blocked from REPORTED (cucumber guard)
EXTERNAL = {"SUPPLIER", "AUTHORITY", "GROUP_REPS", "SITE"}


class TransitionError(ValueError):
    pass


def check_transition(incident, to_state):
    frm = incident.state
    if to_state not in GRAPH.get(frm, []):
        raise TransitionError(f"illegal {frm} -> {to_state}")
    if to_state == "UNDER_INVESTIGATION":
        if not (incident.case_count and incident.common_meals and incident.sample_status):
            raise TransitionError(
                "UNDER_INVESTIGATION requires case count + common session/meals + sample note (incl. explicit none)"
            )
    if to_state == "CONTAINED":
        if not incident.holds.exists():
            raise TransitionError("CONTAINED requires computed exposure scope (at least one hold)")
    if to_state == "RESOLVED":
        if not (incident.cause and incident.corrective_list):
            raise TransitionError("RESOLVED requires cause + corrective list")
        from kitchentrace.evidence.models import EvidenceItem

        if not EvidenceItem.objects.filter(
            org=incident.org, incident=incident, kind="LAB"
        ).exists():
            raise TransitionError("RESOLVED requires lab/result docs")
    if to_state == "DOCUMENTED":
        missing = dossier_gaps(incident)
        if missing:
            raise TransitionError(f"DOCUMENTED blocked, missing: {missing}")
    if to_state == "FALSE_ALARM" and not incident.false_alarm_reason:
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
    if incident.state == "REPORTED" and audience in EXTERNAL:
        raise TransitionError(
            f"external notify to {audience} blocked from REPORTED (verification gate)"
        )
    if incident.state == "REPORTED" and audience == "AUTHORITY":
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
    # auto-created tasks
    from kitchentrace.incidents.models import IncidentTask

    titles = {
        "UNDER_INVESTIGATION": "Run trace + verify samples",
        "CONTAINED": "Verify all holds confirmed",
        "RESOLVED": "Prepare dossier checklist",
        "DOCUMENTED": "Archive evidence chain",
    }.get(to_state)
    if titles:
        IncidentTask.objects.create(org=incident.org, incident=incident, title=titles)
    return incident
