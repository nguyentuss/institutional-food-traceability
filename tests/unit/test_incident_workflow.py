import itertools

import pytest

from kitchentrace.core.enums import Audience, EvidenceKind, HoldState, IncidentState
from kitchentrace.core.errors import IllegalTransition, TransitionBlocked
from kitchentrace.incidents import guards
from kitchentrace.incidents.workflow import IncidentWorkflow
from tests.factories import (
    EvidenceFactory,
    HoldFactory,
    IncidentFactory,
    MealFactory,
    NotificationFactory,
)

S = IncidentState
LEGAL = {
    (S.REPORTED, S.UNDER_INVESTIGATION),
    (S.REPORTED, S.FALSE_ALARM),
    (S.UNDER_INVESTIGATION, S.CONTAINED),
    (S.UNDER_INVESTIGATION, S.FALSE_ALARM),
    (S.CONTAINED, S.RESOLVED),
    (S.RESOLVED, S.DOCUMENTED),
}


@pytest.mark.django_db
@pytest.mark.parametrize(("source", "target"), list(itertools.product(S, S)))
def test_transition_table(org, source, target):
    incident = IncidentFactory(org=org, state=source)
    workflow = IncidentWorkflow(incident)
    if (source, target) in LEGAL:
        assert isinstance(workflow.unmet(target), list)
    else:
        with pytest.raises(IllegalTransition):
            workflow.unmet(target)
        with pytest.raises(IllegalTransition):
            workflow.apply(target)


@pytest.mark.django_db
def test_apply_sets_the_state_without_saving(org):
    incident = IncidentFactory(
        org=org, case_count=2, common_meals_note="x", sample_status="không còn mẫu"
    )
    IncidentWorkflow(incident).apply(S.UNDER_INVESTIGATION)
    assert incident.state == S.UNDER_INVESTIGATION
    incident.refresh_from_db()
    assert incident.state == S.REPORTED


@pytest.mark.django_db
def test_apply_raises_every_unmet_requirement(org):
    incident = IncidentFactory(org=org, case_count=0)
    with pytest.raises(TransitionBlocked) as blocked:
        IncidentWorkflow(incident).apply(S.UNDER_INVESTIGATION)
    assert [r.code for r in blocked.value.unmet] == [
        "case_count",
        "common_meals",
        "sample_status",
    ]
    assert incident.state == S.REPORTED


def _unmet_codes(guard, incident):
    return [r.code for r in guard.unmet(incident)]


@pytest.mark.django_db
def test_investigation_needs_a_case_count(org):
    incident = IncidentFactory(org=org, case_count=0)
    assert _unmet_codes(guards.CaseCountKnown(), incident) == ["case_count"]
    incident.case_count = 2
    assert _unmet_codes(guards.CaseCountKnown(), incident) == []


@pytest.mark.django_db
def test_common_meals_guard_accepts_a_meal_or_a_note(org):
    incident = IncidentFactory(org=org)
    assert _unmet_codes(guards.CommonMealsKnown(), incident) == ["common_meals"]
    incident.common_meals_note = "chưa rõ bữa nào"
    assert _unmet_codes(guards.CommonMealsKnown(), incident) == []
    incident.common_meals_note = ""
    incident.common_meals.add(MealFactory(org=org))
    assert _unmet_codes(guards.CommonMealsKnown(), incident) == []


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("guard", "field", "code"),
    [
        (guards.SampleStatusRecorded, "sample_status", "sample_status"),
        (guards.FalseAlarmReasonGiven, "false_alarm_reason", "false_alarm_reason"),
        (guards.CauseRecorded, "cause", "cause"),
        (guards.CorrectiveActionsRecorded, "corrective_list", "corrective_list"),
    ],
)
def test_a_text_guard_needs_its_text_field(org, guard, field, code):
    incident = IncidentFactory(org=org)
    assert _unmet_codes(guard(), incident) == [code]
    setattr(incident, field, "có")
    assert _unmet_codes(guard(), incident) == []


@pytest.mark.django_db
def test_containment_needs_a_hold(org):
    incident = IncidentFactory(org=org)
    assert _unmet_codes(guards.HasHold(), incident) == ["has_hold"]
    HoldFactory(org=org, incident=incident, state=HoldState.RESOLVED)
    assert _unmet_codes(guards.HasHold(), incident) == ["has_hold"]
    HoldFactory(org=org, incident=incident)
    assert _unmet_codes(guards.HasHold(), incident) == []


@pytest.mark.django_db
def test_lab_evidence_guard_needs_the_lab_kind(org):
    incident = IncidentFactory(org=org)
    EvidenceFactory(org=org, incident=incident, kind=EvidenceKind.NOTE)
    assert _unmet_codes(guards.LabEvidenceAttached(), incident) == ["lab_evidence"]
    EvidenceFactory(org=org, incident=incident, kind=EvidenceKind.LAB)
    assert _unmet_codes(guards.LabEvidenceAttached(), incident) == []


@pytest.mark.django_db
def test_documentation_needs_evidence(org):
    incident = IncidentFactory(org=org)
    assert _unmet_codes(guards.HasEvidence(), incident) == ["has_evidence"]
    EvidenceFactory(org=org, incident=incident)
    assert _unmet_codes(guards.HasEvidence(), incident) == []


@pytest.mark.django_db
def test_has_notification_guard(org):
    incident = IncidentFactory(org=org)
    assert _unmet_codes(guards.HasNotification(), incident) == ["has_notification"]
    NotificationFactory(org=org, incident=incident)
    assert _unmet_codes(guards.HasNotification(), incident) == []


@pytest.mark.django_db
def test_available_lists_each_target_with_unmet(org):
    incident = IncidentFactory(org=org, case_count=3)
    statuses = IncidentWorkflow(incident).available()
    assert [s.target for s in statuses] == [S.UNDER_INVESTIGATION, S.FALSE_ALARM]
    by_target = {s.target: s for s in statuses}
    assert [r.code for r in by_target[S.UNDER_INVESTIGATION].unmet] == [
        "common_meals",
        "sample_status",
    ]
    assert [r.code for r in by_target[S.FALSE_ALARM].unmet] == ["false_alarm_reason"]
    assert not by_target[S.FALSE_ALARM].ready


@pytest.mark.django_db
def test_notify_blockers(org):
    reported = IncidentWorkflow(IncidentFactory(org=org, state=S.REPORTED))
    contained = IncidentWorkflow(IncidentFactory(org=org, state=S.CONTAINED))
    for audience in IncidentWorkflow.EXTERNAL_AUDIENCES:
        assert len(reported.notify_blockers(audience)) == 1
        assert contained.notify_blockers(audience) == []
    assert reported.notify_blockers(Audience.INTERNAL) == []
