"""M5: REPORTED->DOCUMENTED walk, gates, notify block, escalation."""

import pytest

from kitchentrace.incidents.models import HoldAction, Incident
from kitchentrace.incidents.transitions import TransitionError, apply_transition, check_notify


@pytest.mark.django_db
def test_external_notify_blocked_from_reported(seeded):
    inc = Incident.objects.filter(state="REPORTED").first()
    assert inc is not None
    with pytest.raises(TransitionError):
        check_notify(inc, "AUTHORITY")
    with pytest.raises(TransitionError):
        check_notify(inc, "SUPPLIER")
    assert check_notify(inc, "INTERNAL")


@pytest.mark.django_db
def test_full_walk_with_gates(seeded):
    from django.contrib.auth import get_user_model

    from kitchentrace.accounts.models import Organization

    org = Organization.objects.get(name="An Phát Catering")
    mgr = get_user_model().objects.get(username="demo_incident_manager")
    inc = Incident.objects.filter(state="REPORTED").first()
    # missing evidence blocks UNDER_INVESTIGATION? incident seeded complete -> passes
    apply_transition(inc, "UNDER_INVESTIGATION", actor=mgr)
    assert inc.state == "UNDER_INVESTIGATION"
    # CONTAINED requires hold
    with pytest.raises(TransitionError):
        apply_transition(inc, "CONTAINED", actor=mgr)
    from kitchentrace.operations.models import Lot

    pork = Lot.objects.get(proxy_code="LOT-HP-0610-A")
    HoldAction.objects.create(
        org=org, incident=inc, scope_type="LOT", scope_lot=pork, scope_text="pork"
    )
    apply_transition(inc, "CONTAINED", actor=mgr)
    # RESOLVED requires lab + cause
    with pytest.raises(TransitionError):
        apply_transition(inc, "RESOLVED", actor=mgr)
    from kitchentrace.evidence.models import EvidenceItem

    EvidenceItem.objects.create(
        org=org, source="lab", uploader=mgr, kind="LAB", incident=inc, note="PCR neg"
    )
    inc.cause = "cross-holdover"
    inc.corrective_list = "separate batches"
    inc.save()
    apply_transition(inc, "RESOLVED", actor=mgr)
    # DOCUMENTED requires dossier checklist (needs notification)
    from kitchentrace.incidents.models import Notification

    Notification.objects.create(
        org=org,
        incident=inc,
        audience="INTERNAL",
        subject="s",
        body="b",
        state_at_send="RESOLVED",
        sent_by=mgr,
    )
    apply_transition(inc, "DOCUMENTED", actor=mgr)
    assert inc.state == "DOCUMENTED"


@pytest.mark.django_db
def test_hold_confirm_requires_evidence_and_escalates(client_for, seeded):
    from datetime import timedelta

    from django.contrib.auth import get_user_model
    from django.utils import timezone

    org = Incident.objects.first().org
    mgr = get_user_model().objects.get(username="demo_incident_manager")
    inc = Incident.objects.filter(state="REPORTED").first()
    h = HoldAction.objects.create(
        org=org,
        incident=inc,
        scope_type="LOT",
        scope_text="x",
        deadline=timezone.now() - timedelta(hours=1),
        state="ASSIGNED",
    )
    assert h.is_overdue()
    assert h.maybe_escalate()
    assert h.state == "ESCALATED"
    c = client_for(mgr)
    resp = c.post(f"/incidents/{inc.pk}/holds/{h.pk}/confirm/", {})
    assert resp.status_code in (302, 403)
    h.refresh_from_db()
    assert h.state == "ESCALATED"  # empty confirm rejected
