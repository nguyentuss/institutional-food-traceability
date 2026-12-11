"""M5: REPORTED->DOCUMENTED walk, gates, notify block, escalation."""

import pytest

from kitchentrace.core.enums import Role
from kitchentrace.incidents.models import HoldAction, Incident
from kitchentrace.incidents.transitions import (
    TransitionError,
    apply_transition,
    check_notify,
    check_transition,
)
from tests.factories import BatchFactory, IncidentFactory, LotFactory, MealFactory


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
    HoldAction.objects.create(org=org, incident=inc, scope_lot=pork)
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
        scope_note="x",
        deadline=timezone.now() - timedelta(hours=1),
        state="ASSIGNED",
    )
    assert h.is_overdue
    assert h.maybe_escalate()
    assert h.state == "ESCALATED"
    c = client_for(mgr)
    resp = c.post(f"/incidents/{inc.pk}/holds/{h.pk}/confirm/", {})
    assert resp.status_code in (302, 403)
    h.refresh_from_db()
    assert h.state == "ESCALATED"  # empty confirm rejected


@pytest.fixture
def manager_client(org, member, client_for):
    return client_for(member(Role.INCIDENT_MANAGER))


@pytest.mark.django_db
def test_incident_form_refuses_foreign_lot(org, other_org, manager_client):
    foreign = LotFactory(org=other_org)
    resp = manager_client.post(
        "/incidents/new/",
        {"title": "Sự cố thử", "case_count": "2", "suspect_lots": [foreign.pk]},
    )
    assert resp.status_code == 200
    assert resp.context["form"].errors["suspect_lots"]
    assert not Incident.objects.filter(org=org).exists()


@pytest.mark.django_db
def test_incident_form_refuses_text_case_count(org, manager_client):
    resp = manager_client.post("/incidents/new/", {"title": "Sự cố thử", "case_count": "abc"})
    assert resp.status_code == 200
    assert resp.context["form"].errors["case_count"]
    assert not Incident.objects.filter(org=org).exists()


@pytest.mark.django_db
def test_incident_form_saves_relations(org, manager_client):
    lot = LotFactory(org=org)
    resp = manager_client.post(
        "/incidents/new/",
        {"title": "Sự cố thử", "case_count": "3", "suspect_lots": [lot.pk]},
    )
    assert resp.status_code == 302
    inc = Incident.objects.get(org=org)
    assert list(inc.suspect_lots.all()) == [lot]
    assert inc.reported_by is not None


@pytest.mark.django_db
def test_hold_form_refuses_bad_deadline(org, manager_client):
    inc = IncidentFactory(org=org)
    resp = manager_client.post(
        f"/incidents/{inc.pk}/holds/new/", {"scope_note": "Kho lạnh", "deadline": "tomorrow"}
    )
    assert resp.status_code == 200
    assert resp.context["form"].errors["deadline"]
    assert not HoldAction.objects.filter(org=org).exists()


@pytest.mark.django_db
def test_hold_form_refuses_two_scopes(org, manager_client):
    inc = IncidentFactory(org=org)
    lot = LotFactory(org=org)
    batch = BatchFactory(org=org)
    resp = manager_client.post(
        f"/incidents/{inc.pk}/holds/new/", {"scope_lot": lot.pk, "scope_batch": batch.pk}
    )
    assert resp.status_code == 200
    assert resp.context["form"].non_field_errors()
    assert not HoldAction.objects.filter(org=org).exists()


@pytest.mark.django_db
def test_hold_form_sets_state_from_assignee(org, member, manager_client):
    inc = IncidentFactory(org=org)
    lot = LotFactory(org=org)
    keeper = member(Role.STOREKEEPER)
    manager_client.post(f"/incidents/{inc.pk}/holds/new/", {"scope_lot": lot.pk})
    manager_client.post(
        f"/incidents/{inc.pk}/holds/new/", {"scope_lot": lot.pk, "assignee": keeper.pk}
    )
    states = sorted(HoldAction.objects.filter(org=org).values_list("state", flat=True))
    assert states == ["ASSIGNED", "PENDING"]


@pytest.mark.django_db
def test_common_meals_guard_accepts_a_meal_or_a_note(org):
    inc = IncidentFactory(org=org, case_count=2, sample_status="không còn mẫu")
    with pytest.raises(TransitionError):
        check_transition(inc, "UNDER_INVESTIGATION")
    inc.common_meals_note = "chưa rõ bữa nào"
    assert check_transition(inc, "UNDER_INVESTIGATION")
    inc.common_meals_note = ""
    inc.common_meals.add(MealFactory(org=org))
    assert check_transition(inc, "UNDER_INVESTIGATION")
