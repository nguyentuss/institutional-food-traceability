import pytest

from kitchentrace.core.enums import Audience, IncidentState, Role
from kitchentrace.core.errors import NotificationBlocked
from kitchentrace.evidence.models import AuditEntry
from kitchentrace.incidents.models import Notification
from kitchentrace.incidents.services import NotificationService
from tests.factories import IncidentFactory


@pytest.fixture
def service(org, member):
    return NotificationService(org=org, actor=member(Role.INCIDENT_MANAGER))


@pytest.mark.django_db
def test_send_external_in_reported_is_blocked(service, org):
    incident = IncidentFactory(org=org, state=IncidentState.REPORTED)
    with pytest.raises(NotificationBlocked) as blocked:
        service.send(incident, audience=Audience.AUTHORITY)
    assert len(blocked.value.unmet) == 1
    assert not Notification.objects.filter(incident=incident).exists()
    assert not AuditEntry.objects.filter(incident=incident).exists()


@pytest.mark.django_db
def test_send_stores_state_and_simulated_flag(service, org):
    incident = IncidentFactory(org=org, state=IncidentState.CONTAINED)
    sent = service.send(incident, audience=Audience.SUPPLIER, why="Cần giữ lô")
    sent.refresh_from_db()
    assert sent.state_at_send == IncidentState.CONTAINED
    assert sent.simulated_external
    assert sent.subject == "[NCC] Yêu cầu giữ lô"
    assert sent.sent_by == service.actor
    assert AuditEntry.objects.get(incident=incident).action == "notify.SUPPLIER"


@pytest.mark.django_db
@pytest.mark.parametrize("audience", sorted(Audience.values))
def test_simulated_flag_follows_the_four_external_audiences(service, org, audience):
    incident = IncidentFactory(org=org, state=IncidentState.CONTAINED)
    sent = service.send(incident, audience=audience)
    assert sent.simulated_external == (audience != Audience.INTERNAL)


@pytest.mark.django_db
def test_internal_is_open_in_reported(service, org):
    incident = IncidentFactory(org=org, state=IncidentState.REPORTED)
    sent = service.send(incident, audience=Audience.INTERNAL)
    assert not sent.simulated_external
    assert sent.subject == "[Nội bộ] Ghi nhận nghi ngờ"


@pytest.mark.django_db
def test_preview_returns_template_and_a_default(service, org):
    contained = IncidentFactory(org=org, state=IncidentState.CONTAINED)
    subject, body = service.preview(contained, Audience.AUTHORITY)
    assert subject == "[Báo cáo] Nghi ngờ ATTP"
    assert body
    assert service.preview(contained, Audience.INTERNAL) == ("Thông báo", "")
