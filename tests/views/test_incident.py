"""Incident views: the walk REPORTED to DOCUMENTED, the gates, the holds, and the forms."""

import re
from datetime import timedelta

import pytest
from django.utils import timezone

from kitchentrace.core.enums import HoldState, IncidentState, Role
from kitchentrace.incidents.models import HoldAction, Incident, Notification
from kitchentrace.incidents.services import IncidentService
from tests.factories import (
    BatchFactory,
    BatchLotUseFactory,
    EvidenceFactory,
    HoldFactory,
    IncidentFactory,
    LotFactory,
    MealFactory,
    NotificationFactory,
    SessionFactory,
    SessionMealFactory,
)


@pytest.mark.django_db
def test_incident_moves_through_the_gates_in_order(seeded):
    from django.contrib.auth import get_user_model

    from kitchentrace.core.errors import TransitionBlocked
    from kitchentrace.operations.models import Lot

    mgr = get_user_model().objects.get(username="demo_incident_manager")
    service = IncidentService(org=seeded, actor=mgr)
    inc = Incident.objects.filter(state="REPORTED").first()
    service.transition(inc, IncidentState.UNDER_INVESTIGATION)
    with pytest.raises(TransitionBlocked):
        service.transition(inc, IncidentState.CONTAINED)
    HoldFactory(org=seeded, incident=inc, scope_lot=Lot.objects.get(proxy_code="LOT-HP-0610-A"))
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
    NotificationFactory(org=seeded, incident=inc, state_at_send=IncidentState.RESOLVED)
    service.transition(inc, IncidentState.DOCUMENTED)
    inc.refresh_from_db()
    assert inc.state == IncidentState.DOCUMENTED


@pytest.mark.django_db
def test_hold_confirm_requires_evidence(client_for, member, org):
    inc = IncidentFactory(org=org)
    hold = HoldFactory(
        org=org,
        incident=inc,
        scope_lot=None,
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
    hold = HoldFactory(
        org=org,
        incident=inc,
        scope_lot=None,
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


@pytest.fixture
def exposure(org):
    """A contained-ready incident whose suspect lot fed two batches."""
    lot = LotFactory(org=org, external_code="PORK-17")
    batches = [BatchFactory(org=org, dish=dish) for dish in ("Thịt kho", "Canh sườn")]
    for batch in batches:
        BatchLotUseFactory(batch=batch, lot=lot)
    inc = IncidentFactory(org=org, state=IncidentState.UNDER_INVESTIGATION)
    inc.suspect_lots.add(lot)
    return inc, lot, batches


@pytest.mark.django_db
def test_bulk_page_lists_holds_before_post(org, manager_client, exposure):
    inc, lot, batches = exposure
    response = manager_client.get(f"/incidents/{inc.pk}/holds/bulk/")
    assert response.status_code == 200
    html = response.content.decode()
    assert lot.code in html
    assert all(batch.dish in html for batch in batches)
    assert "Sẽ tạo 3 lệnh giữ" in html
    assert not HoldAction.objects.filter(org=org).exists()


@pytest.mark.django_db
def test_bulk_post_places_each_hold_with_assignee_and_deadline(
    org, member, manager_client, exposure
):
    inc = exposure[0]
    keeper = member(Role.STOREKEEPER)
    response = manager_client.post(
        f"/incidents/{inc.pk}/holds/bulk/",
        {"assignee": keeper.pk, "deadline": "2030-01-02T08:30"},
    )
    assert response.status_code == 302
    assert response["Location"] == f"/incidents/{inc.pk}/"
    holds = HoldAction.objects.filter(incident=inc)
    assert holds.count() == 3
    assert {h.assignee for h in holds} == {keeper}
    assert {h.deadline.strftime("%Y-%m-%d") for h in holds} == {"2030-01-02"}
    listed = manager_client.get(f"/incidents/{inc.pk}/holds/").content.decode()
    assert listed.count(f"Phụ trách: {keeper.username}") == 3
    html = manager_client.get(f"/incidents/{inc.pk}/holds/bulk/").content.decode()
    assert "Không còn" in html


@pytest.mark.django_db
def test_bulk_post_refuses_a_bad_deadline(org, manager_client, exposure):
    inc, _, _ = exposure
    response = manager_client.post(f"/incidents/{inc.pk}/holds/bulk/", {"deadline": "mai"})
    assert response.status_code == 200
    assert response.context["form"].errors["deadline"]
    assert not HoldAction.objects.filter(org=org).exists()


@pytest.mark.django_db
def test_assignee_choices_are_own_org_with_permission(org, other_org, member, manager_client):
    inc = IncidentFactory(org=org)
    keeper = member(Role.STOREKEEPER)
    outsider = member(Role.STOREKEEPER, org=other_org)
    readonly = member(Role.AUTHORITY_READONLY)
    for path in ("holds/bulk/", "holds/new/"):
        response = manager_client.get(f"/incidents/{inc.pk}/{path}")
        choices = set(response.context["form"].fields["assignee"].queryset)
        assert keeper in choices
        assert outsider not in choices
        assert readonly not in choices
    refused = manager_client.post(f"/incidents/{inc.pk}/holds/bulk/", {"assignee": outsider.pk})
    assert refused.context["form"].errors["assignee"]


@pytest.mark.django_db
def test_notify_preview_follows_audience(org, manager_client):
    inc = IncidentFactory(org=org, state=IncidentState.CONTAINED)
    html = manager_client.get(f"/incidents/{inc.pk}/notify/?audience=SUPPLIER").content.decode()
    assert 'value="[NCC] Yêu cầu giữ lô"' in html
    assert "Mã lô, hóa đơn, yêu cầu xác nhận." in html
    assert re.search(r'value="SUPPLIER"[^>]*checked', html)
    assert "[Site] Giữ hàng tạm thời" not in html


@pytest.mark.django_db
def test_blocked_audience_shows_reason(org, manager_client):
    inc = IncidentFactory(org=org, state=IncidentState.REPORTED)
    html = manager_client.get(f"/incidents/{inc.pk}/notify/").content.decode()
    assert re.search(r'<input[^>]*value="AUTHORITY"[^>]*disabled', html)
    assert not re.search(r'<input[^>]*value="INTERNAL"[^>]*disabled', html)
    assert "Chưa thể gửi thông báo ra ngoài" in html
    assert "SIMULATED" in html


@pytest.mark.django_db
def test_workspace_hides_buttons_without_permission(org, member, client_for):
    inc = IncidentFactory(
        org=org, state=IncidentState.REPORTED, common_meals_note="x", sample_status="y"
    )
    url = f"/incidents/{inc.pk}/"
    site = client_for(member(Role.SITE_MANAGER)).get(url).content.decode()
    assert "Bước tiếp theo" in site
    assert 'name="to_state"' not in site
    manager = client_for(member(Role.INCIDENT_MANAGER)).get(url).content.decode()
    assert 'name="to_state" value="UNDER_INVESTIGATION"' in manager


@pytest.mark.django_db
def test_workspace_links_the_missing_requirement(org, manager_client, exposure):
    inc, _, _ = exposure
    html = manager_client.get(f"/incidents/{inc.pk}/").content.decode()
    assert f"/incidents/{inc.pk}/holds/bulk/" in html
    assert 'aria-current="step"' in html
    assert "Cần ít nhất một lệnh giữ" in html


@pytest.mark.django_db
def test_transition_blank_text_keeps_the_stored_value(org, manager_client):
    inc = IncidentFactory(
        org=org, state=IncidentState.CONTAINED, cause="Chéo nhiễm", corrective_list="Tách mẻ"
    )
    EvidenceFactory(org=org, incident=inc, kind="LAB")
    response = manager_client.post(
        f"/incidents/{inc.pk}/transition/",
        {"to_state": "RESOLVED", "cause": "", "corrective_list": "", "false_alarm_reason": ""},
    )
    assert response.status_code == 302
    inc.refresh_from_db()
    assert (inc.state, inc.cause, inc.corrective_list) == (
        IncidentState.RESOLVED,
        "Chéo nhiễm",
        "Tách mẻ",
    )


@pytest.mark.django_db
def test_transition_page_opens_on_the_linked_target(org, manager_client):
    inc = IncidentFactory(org=org, state=IncidentState.CONTAINED)
    url = f"/incidents/{inc.pk}/transition/?to=RESOLVED&focus=cause"
    response = manager_client.get(url)
    assert response.context["form"].initial["to_state"] == "RESOLVED"
    assert re.search(r'<input[^>]*name="cause"[^>]*autofocus', response.content.decode())
    other = manager_client.get(f"/incidents/{inc.pk}/transition/?to=NOPE&focus=x").context["form"]
    assert "to_state" not in other.initial


@pytest.mark.django_db
def test_transition_offers_only_legal_targets(org, manager_client):
    inc = IncidentFactory(org=org, state=IncidentState.CONTAINED)
    form = manager_client.get(f"/incidents/{inc.pk}/transition/").context["form"]
    assert [value for value, _ in form.fields["to_state"].choices] == ["RESOLVED"]
    response = manager_client.post(
        f"/incidents/{inc.pk}/transition/", {"to_state": "UNDER_INVESTIGATION"}
    )
    assert response.context["form"].errors["to_state"]


@pytest.mark.django_db
def test_evidence_page_opens_on_the_incident(org, manager_client):
    inc = IncidentFactory(org=org)
    response = manager_client.get(f"/evidence/new/?incident={inc.pk}&kind=LAB")
    assert response.context["form"].initial == {"incident": str(inc.pk), "kind": "LAB"}


@pytest.mark.django_db
def test_incident_lot_options_search(org, other_org, manager_client):
    pork = LotFactory(org=org, external_code="PORK-9")
    held = LotFactory(org=org, external_code="HELD-9", status="HELD")
    LotFactory(org=other_org, external_code="PORK-FOREIGN")
    html = manager_client.get("/incidents/new/lots/", {"q": "PORK"}).content.decode()
    assert pork.code in html
    assert "PORK-FOREIGN" not in html
    assert 'name="suspect_lots"' in html
    shown = manager_client.get("/incidents/new/lots/", {"suspect_lots": [held.pk]}).content.decode()
    assert re.search(rf'value="{held.pk}" checked(?![^>]*disabled)', shown)


@pytest.mark.django_db
def test_report_form_lists_recent_sessions_and_follows_the_date(org, manager_client):
    today = timezone.localdate()
    recent = SessionFactory(org=org, date=today - timedelta(days=2))
    old = SessionFactory(org=org, date=today - timedelta(days=9))
    html = manager_client.get("/incidents/new/").content.decode()
    assert f'name="common_sessions" value="{recent.pk}"' in html
    assert f'value="{old.pk}"' not in html
    date_input = next(t.split(">")[0] for t in html.split("<input") if 'name="session_date"' in t)
    assert "#session-choices input:checked" in date_input
    picked = manager_client.get(
        "/incidents/new/", {"session_date": str(old.date), "common_sessions": [recent.pk]}
    ).content.decode()
    assert f'name="common_sessions" value="{old.pk}"' in picked
    assert re.search(rf'name="common_sessions" value="{recent.pk}"[^>]*checked', picked)


@pytest.mark.django_db
def test_report_form_meals_follow_the_selected_sessions(org, manager_client):
    session = SessionFactory(org=org, date=timezone.localdate() - timedelta(days=30))
    served = MealFactory(org=org, name="Bữa đã phục vụ", date=session.date)
    SessionMealFactory(session=session, meal=served)
    MealFactory(org=org, name="Bữa không liên quan", date=timezone.localdate())
    html = manager_client.get("/incidents/new/", {"common_sessions": [session.pk]}).content.decode()
    assert "Bữa đã phục vụ" in html
    assert "Bữa không liên quan" not in html
    default = manager_client.get("/incidents/new/").content.decode()
    assert "Bữa không liên quan" in default
