import pytest

from kitchentrace.core.enums import EvidenceKind, IncidentState, Role
from kitchentrace.evidence.models import EvidenceItem
from kitchentrace.incidents.models import HoldAction, Incident, Notification
from kitchentrace.operations.models import Delivery
from tests.factories import HoldFactory, IncidentFactory, SupplierFactory


@pytest.mark.django_db
def test_bad_delivery_line_is_a_form_error(org, member, client_for):
    supplier = SupplierFactory(org=org)
    response = client_for(member(Role.KITCHEN_STAFF)).post(
        "/receiving/new/",
        {"supplier": supplier.pk, "invoice_ref": "HD-1", "lines_text": "Thịt heo,abc,kg"},
    )
    assert response.status_code == 200
    assert "Dòng 1" in response.content.decode()
    assert not Delivery.objects.filter(org=org).exists()


@pytest.mark.django_db
def test_delivery_form_names_each_bad_line(org, member, client_for):
    supplier = SupplierFactory(org=org)
    response = client_for(member(Role.KITCHEN_STAFF)).post(
        "/receiving/new/",
        {"supplier": supplier.pk, "lines_text": "Rau,10,kg\n\nCải\nGạo,-4,kg"},
    )
    html = response.content.decode()
    assert "Dòng 3" in html
    assert "Dòng 4" in html
    assert "Dòng 1" not in html


@pytest.mark.django_db
def test_hold_confirm_needs_a_note_or_a_file(org, member, client_for):
    hold = HoldFactory(org=org)
    c = client_for(member(Role.STOREKEEPER))
    url = f"/incidents/{hold.incident_id}/holds/{hold.pk}/confirm/"
    assert c.post(url, {}).status_code == 302
    hold.refresh_from_db()
    assert hold.state != "CONFIRMED"
    assert c.post(url, {"evidence_note": "Đã niêm phong"}).status_code == 302
    hold.refresh_from_db()
    assert hold.state == "CONFIRMED"
    assert hold.confirmed_by is not None


@pytest.mark.django_db
def test_transition_form_refuses_unknown_state(org, member, client_for):
    incident = IncidentFactory(org=org)
    response = client_for(member(Role.INCIDENT_MANAGER)).post(
        f"/incidents/{incident.pk}/transition/", {"to_state": "NOWHERE"}
    )
    assert response.status_code == 200
    assert response.context["form"].errors["to_state"]


@pytest.mark.django_db
def test_transition_saves_lab_note_and_moves_state(org, member, client_for):
    incident = IncidentFactory(org=org, case_count=2, sample_status="không còn mẫu")
    incident.common_meals_note = "chưa rõ"
    incident.save()
    response = client_for(member(Role.INCIDENT_MANAGER)).post(
        f"/incidents/{incident.pk}/transition/",
        {"to_state": "UNDER_INVESTIGATION", "lab_note": "Mẫu gửi lab"},
    )
    assert response.status_code == 302
    incident.refresh_from_db()
    assert incident.state == IncidentState.UNDER_INVESTIGATION
    assert EvidenceItem.objects.get(incident=incident).kind == EvidenceKind.LAB


@pytest.mark.django_db
def test_blocked_transition_keeps_the_entered_cause(org, member, client_for):
    incident = IncidentFactory(org=org)
    client_for(member(Role.INCIDENT_MANAGER)).post(
        f"/incidents/{incident.pk}/transition/", {"to_state": "RESOLVED", "cause": "Bảo quản"}
    )
    incident.refresh_from_db()
    assert incident.state == IncidentState.REPORTED
    assert incident.cause == "Bảo quản"


@pytest.mark.django_db
def test_notify_blocks_external_audience_from_reported(org, member, client_for):
    incident = IncidentFactory(org=org)
    c = client_for(member(Role.INCIDENT_MANAGER))
    c.post(f"/incidents/{incident.pk}/notify/", {"audience": "AUTHORITY"})
    assert not Notification.objects.filter(org=org).exists()
    c.post(f"/incidents/{incident.pk}/notify/", {"audience": "INTERNAL", "why": "Báo nội bộ"})
    notification = Notification.objects.get(org=org)
    assert notification.subject == "[Nội bộ] Ghi nhận nghi ngờ"
    assert notification.state_at_send == IncidentState.REPORTED


@pytest.mark.django_db
def test_evidence_form_saves_item_with_uploader(org, member, client_for):
    user = member(Role.KITCHEN_STAFF)
    incident = IncidentFactory(org=org)
    response = client_for(user).post(
        "/evidence/new/", {"kind": "NOTE", "note": "Ảnh kho", "incident": incident.pk}
    )
    assert response.status_code == 302
    item = EvidenceItem.objects.get(org=org)
    assert (item.uploader, item.incident) == (user, incident)


@pytest.mark.django_db
def test_incident_and_hold_creation_write_audit_entries(org, member, client_for):
    c = client_for(member(Role.INCIDENT_MANAGER))
    c.post("/incidents/new/", {"title": "Sự cố", "case_count": "2"})
    incident = Incident.objects.get(org=org)
    c.post(f"/incidents/{incident.pk}/holds/new/", {"scope_note": "Kho lạnh"})
    assert HoldAction.objects.filter(org=org).count() == 1
    actions = sorted(incident.audit_entries.values_list("action", flat=True))
    assert actions == ["hold.create", "incident.create"]
