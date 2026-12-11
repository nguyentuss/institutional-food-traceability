"""Incident views: the walk REPORTED to DOCUMENTED, the gates, the holds, and the forms."""

from datetime import timedelta

import pytest
from django.utils import timezone

from kitchentrace.core.enums import HoldState, IncidentState, Role
from kitchentrace.incidents.models import HoldAction, Incident, Notification
from kitchentrace.incidents.services import IncidentService
from tests.factories import BatchFactory, IncidentFactory, LotFactory


@pytest.mark.django_db
def test_full_walk_with_gates(seeded):
    from django.contrib.auth import get_user_model

    from kitchentrace.core.errors import TransitionBlocked
    from kitchentrace.operations.models import Lot

    mgr = get_user_model().objects.get(username="demo_incident_manager")
    service = IncidentService(org=seeded, actor=mgr)
    inc = Incident.objects.filter(state="REPORTED").first()
    service.transition(inc, IncidentState.UNDER_INVESTIGATION)
    with pytest.raises(TransitionBlocked):
        service.transition(inc, IncidentState.CONTAINED)
    HoldAction.objects.create(
        org=seeded, incident=inc, scope_lot=Lot.objects.get(proxy_code="LOT-HP-0610-A")
    )
    service.transition(inc, IncidentState.CONTAINED)
    with pytest.raises(TransitionBlocked) as blocked:
        service.transition(inc, IncidentState.RESOLVED)
    assert [r.code for r in blocked.value.unmet] == ["cause", "corrective_list", "lab_evidence"]
    service.transition(
        inc,
        IncidentState.RESOLVED,
        cause="cross-holdover",
        corrective_list="separate batches",
        lab_note="PCR neg",
    )
    with pytest.raises(TransitionBlocked) as blocked:
        service.transition(inc, IncidentState.DOCUMENTED)
    assert [r.code for r in blocked.value.unmet] == ["has_notification"]
    Notification.objects.create(
        org=seeded,
        incident=inc,
        audience="INTERNAL",
        subject="s",
        body="b",
        state_at_send="RESOLVED",
    )
    service.transition(inc, IncidentState.DOCUMENTED)
    inc.refresh_from_db()
    assert inc.state == IncidentState.DOCUMENTED


@pytest.mark.django_db
def test_hold_confirm_requires_evidence(client_for, member, org):
    inc = IncidentFactory(org=org)
    hold = HoldAction.objects.create(
        org=org,
        incident=inc,
        scope_note="x",
        deadline=timezone.now() - timedelta(hours=1),
        state=HoldState.ESCALATED,
    )
    resp = client_for(member(Role.INCIDENT_MANAGER)).post(
        f"/incidents/{inc.pk}/holds/{hold.pk}/confirm/", {}
    )
    assert resp.status_code == 302
    hold.refresh_from_db()
    assert hold.state == HoldState.ESCALATED  # empty confirm rejected


@pytest.mark.django_db
def test_get_by_readonly_role_changes_no_hold(client_for, member, org):
    inc = IncidentFactory(org=org)
    hold = HoldAction.objects.create(
        org=org,
        incident=inc,
        scope_note="x",
        deadline=timezone.now() - timedelta(hours=1),
        state=HoldState.ASSIGNED,
    )
    client = client_for(member(Role.AUTHORITY_READONLY))
    assert client.get("/incidents/").status_code == 200
    response = client.get(f"/incidents/{inc.pk}/holds/")
    assert response.status_code == 200
    assert "Quá hạn" in response.content.decode()
    hold.refresh_from_db()
    assert hold.state == HoldState.ASSIGNED


@pytest.mark.django_db
def test_blocked_transition_shows_requirements(org, manager_client):
    inc = IncidentFactory(org=org, case_count=2)
    resp = manager_client.post(
        f"/incidents/{inc.pk}/transition/",
        {"to_state": "UNDER_INVESTIGATION", "cause": "Gõ dở"},
    )
    assert resp.status_code == 200
    html = resp.content.decode()
    assert "Cần chọn món ăn chung" in html
    assert "Cần ghi tình trạng mẫu lưu" in html
    assert 'value="Gõ dở"' in html
    inc.refresh_from_db()
    assert (inc.state, inc.cause) == (IncidentState.REPORTED, "")


@pytest.mark.django_db
def test_transition_page_lists_unmet_requirements(org, manager_client):
    inc = IncidentFactory(org=org, case_count=2)
    html = manager_client.get(f"/incidents/{inc.pk}/transition/").content.decode()
    assert "Cần ghi tình trạng mẫu lưu" in html
    assert "Cần ghi lý do báo động giả" in html


@pytest.mark.django_db
def test_transition_view_moves_the_state(org, manager_client):
    inc = IncidentFactory(org=org, case_count=2, common_meals_note="x", sample_status="y")
    resp = manager_client.post(
        f"/incidents/{inc.pk}/transition/", {"to_state": "UNDER_INVESTIGATION"}
    )
    assert resp.status_code == 302
    inc.refresh_from_db()
    assert inc.state == IncidentState.UNDER_INVESTIGATION


@pytest.mark.django_db
def test_external_notify_is_refused_in_reported(org, manager_client):
    inc = IncidentFactory(org=org)
    resp = manager_client.post(f"/incidents/{inc.pk}/notify/", {"audience": "AUTHORITY"})
    assert resp.status_code == 200
    assert "Chưa thể gửi thông báo ra ngoài" in resp.content.decode()
    assert not Notification.objects.filter(incident=inc).exists()


@pytest.mark.django_db
def test_notify_sends_when_contained(org, manager_client):
    inc = IncidentFactory(org=org, state=IncidentState.CONTAINED)
    resp = manager_client.post(f"/incidents/{inc.pk}/notify/", {"audience": "AUTHORITY"})
    assert resp.status_code == 302
    sent = Notification.objects.get(incident=inc)
    assert sent.simulated_external


@pytest.mark.django_db
def test_hold_release_view_frees_the_lot(org, manager_client):
    from kitchentrace.incidents.services import HoldService

    inc = IncidentFactory(org=org)
    lot = LotFactory(org=org)
    hold = HoldService(org=org, actor=None).place(inc, scope_lot=lot)
    url = f"/incidents/{inc.pk}/holds/{hold.pk}/release/"
    assert manager_client.post(url, {}).status_code == 302
    hold.refresh_from_db()
    assert hold.state == HoldState.PENDING
    assert manager_client.post(url, {"note": "Lab đạt"}).status_code == 302
    hold.refresh_from_db()
    lot.refresh_from_db()
    assert (hold.state, lot.status) == (HoldState.RESOLVED, "AVAILABLE")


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
