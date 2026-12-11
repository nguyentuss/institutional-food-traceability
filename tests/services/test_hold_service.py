from datetime import timedelta
from io import StringIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.utils import timezone

from kitchentrace.core.enums import HoldState, LotStatus, Role
from kitchentrace.core.errors import HeldLotError, IllegalTransition
from kitchentrace.evidence.models import AuditEntry
from kitchentrace.incidents.models import HoldAction
from kitchentrace.incidents.services import HoldService
from kitchentrace.lineage.service import TraceService
from kitchentrace.operations.models import PreparationBatch
from kitchentrace.operations.services import BatchService
from tests.factories import (
    BatchFactory,
    BatchLotUseFactory,
    HoldFactory,
    IncidentFactory,
    LotFactory,
)


@pytest.fixture
def service(org, member):
    return HoldService(org=org, actor=member(Role.INCIDENT_MANAGER))


@pytest.fixture
def incident(org):
    return IncidentFactory(org=org)


@pytest.mark.django_db
def test_place_hold_sets_lot_held(service, org, incident):
    lot = LotFactory(org=org)
    hold = service.place(incident, scope_lot=lot)
    lot.refresh_from_db()
    assert (lot.status, hold.state) == (LotStatus.HELD, HoldState.PENDING)
    assert AuditEntry.objects.filter(action="hold.create", incident=incident).count() == 1


@pytest.mark.django_db
def test_place_with_assignee_is_assigned(service, org, incident, member):
    hold = service.place(incident, scope_note="Kho lạnh", assignee=member(Role.STOREKEEPER))
    assert hold.state == HoldState.ASSIGNED


@pytest.mark.django_db
def test_held_lot_cannot_enter_batch(service, org, incident, member):
    lot = LotFactory(org=org)
    service.place(incident, scope_lot=lot)
    batches = BatchService(org=org, actor=member(Role.KITCHEN_STAFF))
    with pytest.raises(HeldLotError):
        batches.record_batch(dish="Canh", kitchen="Bếp", lots=[lot])

    assert not PreparationBatch.objects.filter(org=org).exists()


@pytest.mark.django_db
def test_release_frees_lot(service, org, incident):
    lot = LotFactory(org=org)
    hold = service.place(incident, scope_lot=lot)
    service.release(hold, note="Kết quả lab đạt")
    lot.refresh_from_db()
    hold.refresh_from_db()
    assert (lot.status, hold.state) == (LotStatus.AVAILABLE, HoldState.RESOLVED)
    assert AuditEntry.objects.filter(action="hold.released").count() == 1


@pytest.mark.django_db
def test_release_keeps_lot_held_for_second_hold(service, org, incident):
    lot = LotFactory(org=org)
    first = service.place(incident, scope_lot=lot)
    service.place(incident, scope_lot=lot)
    service.release(first, note="Gỡ lệnh thứ nhất")
    lot.refresh_from_db()
    assert lot.status == LotStatus.HELD


@pytest.mark.django_db
def test_release_needs_a_note(service, org, incident):
    hold = service.place(incident, scope_lot=LotFactory(org=org))
    with pytest.raises(IllegalTransition):
        service.release(hold, note="  ")


@pytest.mark.django_db
def test_confirm_needs_note_or_file(service, org, incident):
    hold = service.place(incident, scope_note="Kho lạnh")
    with pytest.raises(IllegalTransition):
        service.confirm(hold)
    hold.refresh_from_db()
    assert hold.state == HoldState.PENDING
    service.confirm(hold, note="Đã cách ly")
    hold.refresh_from_db()
    assert (hold.state, hold.confirmed_by) == (HoldState.CONFIRMED, service.actor)
    assert hold.confirmed_at is not None


@pytest.mark.django_db
def test_confirm_accepts_a_file(service, org, incident):
    hold = service.place(incident, scope_note="Kho lạnh")
    photo = SimpleUploadedFile("a.png", b"x", content_type="image/png")
    service.confirm(hold, file=photo)
    hold.refresh_from_db()
    assert hold.state == HoldState.CONFIRMED
    assert hold.evidence_file


def _overdue_hold(org, incident, state=HoldState.PENDING):
    return HoldFactory(
        org=org, incident=incident, state=state, deadline=timezone.now() - timedelta(hours=1)
    )


@pytest.mark.django_db
def test_escalate_is_safe_to_run_twice(org, incident):
    hold = _overdue_hold(org, incident, HoldState.ASSIGNED)
    _overdue_hold(org, incident, HoldState.CONFIRMED)
    assert HoldService.escalate_overdue() == 1
    assert HoldService.escalate_overdue() == 0
    hold.refresh_from_db()
    assert hold.state == HoldState.ESCALATED
    entries = AuditEntry.objects.filter(action="hold.escalated")
    assert entries.count() == 1
    assert entries.get().actor is None


@pytest.mark.django_db
def test_escalate_leaves_a_hold_before_its_deadline(org, incident):
    hold = HoldFactory(org=org, incident=incident, deadline=timezone.now() + timedelta(hours=1))
    assert HoldService.escalate_overdue() == 0
    hold.refresh_from_db()
    assert hold.state == HoldState.PENDING


@pytest.mark.django_db
def test_command_prints_count(org, incident):
    _overdue_hold(org, incident)
    out = StringIO()
    call_command("escalate_overdue_holds", stdout=out)
    assert out.getvalue().strip() == "1"


@pytest.fixture
def scope(org, incident):
    """A suspect lot that two batches used, one of them linked to no other lot."""
    lot = LotFactory(org=org)
    batches = [BatchFactory(org=org, dish=f"Món {n}") for n in range(2)]
    for batch in batches:
        BatchLotUseFactory(batch=batch, lot=lot)
    incident.suspect_lots.add(lot)
    return lot, batches, TraceService(org).forward([lot])


@pytest.mark.django_db
def test_place_for_scope_creates_lot_and_batch_holds(service, incident, scope, member):
    lot, batches, result = scope
    keeper = member(Role.STOREKEEPER)
    deadline = timezone.now() + timedelta(hours=4)
    holds = service.place_for_scope(incident, result, assignee=keeper, deadline=deadline)
    assert len(holds) == 3
    assert {h.scope_lot_id for h in holds if h.scope_lot_id} == {lot.pk}
    assert {h.scope_batch_id for h in holds if h.scope_batch_id} == {b.pk for b in batches}
    assert {(h.assignee, h.deadline, h.state) for h in holds} == {
        (keeper, deadline, HoldState.ASSIGNED)
    }
    lot.refresh_from_db()
    assert lot.status == LotStatus.HELD
    assert AuditEntry.objects.filter(action="hold.create", incident=incident).count() == 3


@pytest.mark.django_db
def test_place_for_scope_is_safe_to_run_twice(service, incident, scope):
    _, _, result = scope
    assert len(service.place_for_scope(incident, result, assignee=None, deadline=None)) == 3
    assert service.place_for_scope(incident, result, assignee=None, deadline=None) == []
    assert HoldAction.objects.filter(incident=incident).count() == 3


@pytest.mark.django_db
def test_place_for_scope_places_again_after_a_release(service, incident, scope):
    _, _, result = scope
    first = service.place_for_scope(incident, result, assignee=None, deadline=None)
    service.release(first[0], note="Lab đạt")
    again = service.place_for_scope(incident, result, assignee=None, deadline=None)
    assert [h.scope_label for h in again] == [first[0].scope_label]
