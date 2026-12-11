"""What the incident workspace shows: the stepper and the card of the next step."""

from dataclasses import dataclass
from typing import Literal

from django.urls import reverse

from kitchentrace.core.enums import EvidenceKind, IncidentState, Role
from kitchentrace.core.policy import POLICY, Permission
from kitchentrace.incidents.models import Incident
from kitchentrace.incidents.workflow import IncidentWorkflow, Requirement, TransitionStatus

MAIN_STATES = (
    IncidentState.REPORTED,
    IncidentState.UNDER_INVESTIGATION,
    IncidentState.CONTAINED,
    IncidentState.RESOLVED,
    IncidentState.DOCUMENTED,
)


@dataclass(frozen=True)
class Step:
    state: IncidentState
    label: str
    status: Literal["done", "current", "todo"]


class Stepper:
    def __init__(self, incident: Incident):
        self.incident = incident

    def steps(self) -> list[Step]:
        """The five main states. `FALSE_ALARM` marks no step, and the page shows it as a note."""
        state = self.incident.state
        current = MAIN_STATES.index(state) if state in MAIN_STATES else None
        steps = []
        for index, main in enumerate(MAIN_STATES):
            status: Literal["done", "current", "todo"]
            if current is None or index > current:
                status = "todo"
            elif index == current:
                status = "current"
            else:
                status = "done"
            steps.append(Step(main, str(IncidentState(main).label), status))
        return steps


@dataclass(frozen=True)
class RequirementLink:
    requirement: Requirement
    url: str | None  # the page where the user supplies the item
    label: str


# A text requirement has a field on the transition page. The three report fields have no page.
_TEXT_FIELDS = frozenset({"cause", "corrective_list", "false_alarm_reason"})
_EVIDENCE_CODES = frozenset({"lab_evidence", "has_evidence"})


class NextStep:
    def __init__(self, incident: Incident, policy_role: Role):
        self.incident = incident
        self.role = policy_role

    @property
    def can_transition(self) -> bool:
        return POLICY.allows(self.role, Permission.INCIDENT_TRANSITION)

    def _allowed(self, permission: Permission) -> bool:
        return POLICY.allows(self.role, permission)

    def _link(self, requirement: Requirement, target: IncidentState) -> RequirementLink:
        pk = self.incident.pk
        code = requirement.code
        label = str(requirement.message)
        url = None
        if code == "has_hold" and self._allowed(Permission.HOLD_MANAGE):
            url = reverse("hold_bulk_new", kwargs={"pk": pk})
        elif code in _EVIDENCE_CODES and self._allowed(Permission.EVIDENCE_CREATE):
            query = f"incident={pk}" + (
                f"&kind={EvidenceKind.LAB}" if code == "lab_evidence" else ""
            )
            url = f"{reverse('evidence_new')}?{query}"
        elif code == "has_notification" and self._allowed(Permission.NOTIFY_SEND):
            url = reverse("incident_notify", kwargs={"pk": pk})
        elif code in _TEXT_FIELDS and self.can_transition:
            url = f"{reverse('incident_transition', kwargs={'pk': pk})}?to={target}&focus={code}"
        return RequirementLink(requirement, url, label)

    def targets(self) -> list[tuple[TransitionStatus, list[RequirementLink]]]:
        return [
            (status, [self._link(r, status.target) for r in status.unmet])
            for status in IncidentWorkflow(self.incident).available()
        ]
