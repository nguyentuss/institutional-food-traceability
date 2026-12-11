from kitchentrace.core.enums import IncidentState
from kitchentrace.incidents.models import Incident
from kitchentrace.incidents.presenters import Stepper

S = IncidentState


def _statuses(state):
    return [step.status for step in Stepper(Incident(state=state)).steps()]


def test_stepper_marks_states():
    assert _statuses(S.CONTAINED) == ["done", "done", "current", "todo", "todo"]
    assert [s.state for s in Stepper(Incident(state=S.CONTAINED)).steps()] == [
        S.REPORTED,
        S.UNDER_INVESTIGATION,
        S.CONTAINED,
        S.RESOLVED,
        S.DOCUMENTED,
    ]


def test_stepper_marks_the_ends():
    assert _statuses(S.REPORTED) == ["current", "todo", "todo", "todo", "todo"]
    assert _statuses(S.DOCUMENTED) == ["done", "done", "done", "done", "current"]


def test_false_alarm_marks_no_main_step():
    assert _statuses(S.FALSE_ALARM) == ["todo"] * 5
