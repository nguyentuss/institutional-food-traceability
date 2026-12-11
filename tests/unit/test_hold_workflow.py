import itertools
from datetime import timedelta

import pytest
from django.utils import timezone

from kitchentrace.core.enums import HoldState, Role
from kitchentrace.core.errors import IllegalTransition
from kitchentrace.incidents.workflow import HoldWorkflow
from tests.factories import HoldFactory

H = HoldState
LEGAL = {
    (H.PENDING, H.ASSIGNED),
    (H.PENDING, H.CONFIRMED),
    (H.ASSIGNED, H.CONFIRMED),
    (H.ESCALATED, H.CONFIRMED),
    (H.PENDING, H.ESCALATED),
    (H.ASSIGNED, H.ESCALATED),
    (H.PENDING, H.RESOLVED),
    (H.ASSIGNED, H.RESOLVED),
    (H.ESCALATED, H.RESOLVED),
    (H.CONFIRMED, H.RESOLVED),
}


@pytest.mark.django_db
@pytest.mark.parametrize(("source", "target"), list(itertools.product(H, H)))
def test_hold_transition_table(org, member, source, target):
    hold = HoldFactory(
        org=org,
        state=source,
        assignee=member(Role.STOREKEEPER),
        deadline=timezone.now() - timedelta(hours=1),
    )
    workflow = HoldWorkflow(hold)
    assert workflow.can(target) == ((source, target) in LEGAL)
    if (source, target) in LEGAL:
        workflow.apply(target)
        assert hold.state == target
    else:
        with pytest.raises(IllegalTransition):
            workflow.apply(target)


@pytest.mark.django_db
def test_assigned_needs_an_assignee_and_escalated_needs_a_late_deadline(org, member):
    hold = HoldFactory(org=org, deadline=timezone.now() + timedelta(hours=1))
    assert not HoldWorkflow(hold).can(H.ASSIGNED)
    assert not HoldWorkflow(hold).can(H.ESCALATED)
    hold.assignee = member(Role.STOREKEEPER)
    assert HoldWorkflow(hold).can(H.ASSIGNED)
