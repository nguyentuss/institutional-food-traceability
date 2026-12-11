import pytest

from kitchentrace.core.enums import EvidenceKind, IncidentState, Role
from kitchentrace.core.errors import IllegalTransition, TransitionBlocked
from kitchentrace.evidence.models import AuditEntry, EvidenceItem
from kitchentrace.incidents.services import IncidentService
from tests.factories import HoldFactory, IncidentFactory


@pytest.fixture
def service(org, member):
    return IncidentService(org=org, actor=member(Role.INCIDENT_MANAGER))


@pytest.mark.django_db
def test_blocked_transition_saves_nothing(service, org):
    incident = IncidentFactory(org=org, state=IncidentState.CONTAINED)
    with pytest.raises(TransitionBlocked) as blocked:
        service.transition(
            incident, IncidentState.RESOLVED, cause="Chéo nhiễm", lab_note="PCR âm tính"
        )
    assert [r.code for r in blocked.value.unmet] == ["corrective_list"]
    incident.refresh_from_db()
    assert incident.cause == ""
    assert incident.state == IncidentState.CONTAINED
    assert not EvidenceItem.objects.filter(incident=incident, kind=EvidenceKind.LAB).exists()
    assert not AuditEntry.objects.filter(incident=incident).exists()


@pytest.mark.django_db
def test_lab_note_creates_lab_evidence_that_passes_the_guard(service, org):
    incident = IncidentFactory(org=org, state=IncidentState.CONTAINED)
    service.transition(
        incident,
        IncidentState.RESOLVED,
        cause="Chéo nhiễm",
        corrective_list="Tách mẻ",
        lab_note="PCR âm tính",
    )
    incident.refresh_from_db()
    assert (incident.state, incident.cause) == (IncidentState.RESOLVED, "Chéo nhiễm")
    assert EvidenceItem.objects.get(incident=incident, kind=EvidenceKind.LAB).note == "PCR âm tính"


@pytest.mark.django_db
def test_transition_writes_audit(service, org):
    incident = IncidentFactory(org=org, state=IncidentState.UNDER_INVESTIGATION)
    HoldFactory(org=org, incident=incident)
    service.transition(incident, IncidentState.CONTAINED)
    entry = AuditEntry.objects.get(incident=incident)
    assert entry.action == "incident UNDER_INVESTIGATION->CONTAINED"
    assert entry.actor == service.actor


@pytest.mark.django_db
def test_illegal_target_raises(service, org):
    incident = IncidentFactory(org=org)
    with pytest.raises(IllegalTransition):
        service.transition(incident, IncidentState.DOCUMENTED)
