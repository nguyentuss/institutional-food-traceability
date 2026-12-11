"""The legal steps of an incident and of a hold. A workflow sets the state and does not save it."""

from dataclasses import dataclass
from datetime import datetime
from functools import cache
from typing import TYPE_CHECKING, Protocol

from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from kitchentrace.core.enums import Audience, HoldState, IncidentState
from kitchentrace.core.errors import IllegalTransition, TransitionBlocked
from kitchentrace.incidents.models import HoldAction, Incident

if TYPE_CHECKING:
    from django_stubs_ext import StrOrPromise


@dataclass(frozen=True)
class Requirement:
    code: str  # for example "cause"
    message: "StrOrPromise"  # Vietnamese text for the page, may be a lazy translation

    def __str__(self) -> str:
        return str(self.message)


class Guard(Protocol):
    def unmet(self, incident: Incident) -> list[Requirement]: ...


@dataclass(frozen=True)
class Transition:
    source: IncidentState
    target: IncidentState
    guards: tuple[Guard, ...]


@dataclass(frozen=True)
class TransitionStatus:
    target: IncidentState
    unmet: tuple[Requirement, ...]

    @property
    def ready(self) -> bool:
        return not self.unmet


@cache
def _transitions() -> tuple[Transition, ...]:
    from kitchentrace.incidents import guards as g  # the guards import `Requirement` from here

    state = IncidentState
    return (
        Transition(
            state.REPORTED,
            state.UNDER_INVESTIGATION,
            (g.CaseCountKnown(), g.CommonMealsKnown(), g.SampleStatusRecorded()),
        ),
        Transition(state.REPORTED, state.FALSE_ALARM, (g.FalseAlarmReasonGiven(),)),
        Transition(state.UNDER_INVESTIGATION, state.CONTAINED, (g.HasHold(),)),
        Transition(state.UNDER_INVESTIGATION, state.FALSE_ALARM, (g.FalseAlarmReasonGiven(),)),
        Transition(
            state.CONTAINED,
            state.RESOLVED,
            (g.CauseRecorded(), g.CorrectiveActionsRecorded(), g.LabEvidenceAttached()),
        ),
        Transition(
            state.RESOLVED,
            state.DOCUMENTED,
            (
                g.CauseRecorded(),
                g.CorrectiveActionsRecorded(),
                g.HasEvidence(),
                g.HasNotification(),
            ),
        ),
    )


class _LazyTransitions:
    """The guards import this module, so the table is built on first use."""

    def __get__(self, obj: object, owner: type | None = None) -> tuple[Transition, ...]:
        return _transitions()


class IncidentWorkflow:
    TRANSITIONS = _LazyTransitions()
    EXTERNAL_AUDIENCES = frozenset(
        {Audience.SITE, Audience.SUPPLIER, Audience.AUTHORITY, Audience.GROUP_REPS}
    )

    def __init__(self, incident: Incident):
        self.incident = incident

    def _find(self, target: IncidentState) -> Transition:
        for transition in self.TRANSITIONS:
            if transition.source == self.incident.state and transition.target == target:
                return transition
        raise IllegalTransition(
            _("Không thể chuyển từ %(source)s sang %(target)s.")
            % {"source": self.incident.state, "target": target}
        )

    def available(self) -> list[TransitionStatus]:
        return [
            TransitionStatus(t.target, tuple(self.unmet(t.target)))
            for t in self.TRANSITIONS
            if t.source == self.incident.state
        ]

    def unmet(self, target: IncidentState) -> list[Requirement]:
        transition = self._find(target)
        return [r for guard in transition.guards for r in guard.unmet(self.incident)]

    def apply(self, target: IncidentState) -> None:
        unmet = self.unmet(target)
        if unmet:
            raise TransitionBlocked(unmet)
        self.incident.state = target

    def notify_blockers(self, audience: Audience) -> list[Requirement]:
        if self.incident.state == IncidentState.REPORTED and audience in self.EXTERNAL_AUDIENCES:
            return [
                Requirement(
                    "external_notify",
                    _(
                        "Chưa thể gửi thông báo ra ngoài khi sự cố còn ở trạng thái Đã báo. "
                        "Cần chuyển sang Điều tra trước."
                    ),
                )
            ]
        return []


class HoldWorkflow:
    SOURCES = {
        HoldState.ASSIGNED: frozenset({HoldState.PENDING}),
        HoldState.CONFIRMED: frozenset(
            {HoldState.PENDING, HoldState.ASSIGNED, HoldState.ESCALATED}
        ),
        HoldState.ESCALATED: frozenset({HoldState.PENDING, HoldState.ASSIGNED}),
        HoldState.RESOLVED: frozenset(
            {HoldState.PENDING, HoldState.ASSIGNED, HoldState.ESCALATED, HoldState.CONFIRMED}
        ),
    }

    def __init__(self, hold: HoldAction, now: datetime | None = None):
        self.hold = hold
        self.now = now

    def _now(self) -> datetime:
        return self.now or timezone.now()

    def can(self, target: HoldState) -> bool:
        if self.hold.state not in self.SOURCES.get(target, ()):
            return False
        if target == HoldState.ASSIGNED:
            return self.hold.assignee_id is not None
        if target == HoldState.ESCALATED:
            deadline = self.hold.deadline
            return bool(deadline and self._now() > deadline)
        return True

    def apply(self, target: HoldState) -> None:
        if not self.can(target):
            raise IllegalTransition(
                _("Không thể chuyển lệnh giữ từ %(source)s sang %(target)s.")
                % {"source": self.hold.state, "target": target}
            )
        self.hold.state = target
