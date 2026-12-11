from decimal import Decimal

import pytest

from kitchentrace.core.enums import DeliveryState, LotStatus, Provenance, Role
from kitchentrace.core.errors import DomainError
from kitchentrace.evidence.models import AuditEntry
from kitchentrace.lineage.graph import NodeKind
from kitchentrace.lineage.service import TraceService
from kitchentrace.operations.models import MealBatch
from kitchentrace.operations.queries import ExceptionQueue
from kitchentrace.operations.services import (
    BatchService,
    ReceivingService,
    SampleService,
    SessionService,
)
from tests.factories import (
    BatchFactory,
    BatchLotUseFactory,
    DeliveryFactory,
    DeliveryLineFactory,
    LotFactory,
    MealFactory,
    SampleFactory,
    SessionFactory,
)


@pytest.fixture
def actor(member):
    return member(Role.STOREKEEPER)


@pytest.fixture
def queue(org):
    return ExceptionQueue(org)


def _proxy_lot(org, **extra):
    return LotFactory(org=org, external_code=None, proxy_code="PROXY-1", **extra)


def _flagged_delivery(org, original=None):
    original = original or DeliveryFactory(org=org)
    return DeliveryFactory(
        org=org,
        supplier=original.supplier,
        state=DeliveryState.DUPLICATE_FLAGGED,
        duplicate_of=original,
    )


@pytest.mark.django_db
def test_set_lot_code_clears_exception(org, actor, queue):
    lot = _proxy_lot(org)
    ReceivingService(org=org, actor=actor).set_lot_code(lot, external_code="NCC-9")
    lot.refresh_from_db()
    assert lot not in queue.lots_without_code()
    assert (lot.external_code, lot.proxy_code) == ("NCC-9", "PROXY-1")
    graph = TraceService(org).forward([lot]).graph
    root = next(node for node in graph.nodes_of(NodeKind.LOT) if node.key.id == str(lot.pk))
    assert root.provenance == Provenance.CONFIRMED
    assert AuditEntry.objects.get(org=org, action="lot.set_code").detail


@pytest.mark.django_db
def test_set_lot_code_refuses_used_code(org, actor):
    first = LotFactory(org=org, external_code="NCC-9")
    lot = _proxy_lot(org, supplier=first.supplier, product=first.product)
    with pytest.raises(DomainError):
        ReceivingService(org=org, actor=actor).set_lot_code(lot, external_code="NCC-9")
    lot.refresh_from_db()
    assert lot.external_code is None


@pytest.mark.django_db
def test_link_sample_clears_exception(org, actor, queue):
    sample = SampleFactory(org=org, provenance=Provenance.UNCERTAIN)
    batch, session = BatchFactory(org=org), SessionFactory(org=org)
    SampleService(org=org, actor=actor).link_sample(sample, batch=batch, session=session)
    sample.refresh_from_db()
    assert sample not in queue.unlinked_samples()
    assert sample.provenance == Provenance.CONFIRMED
    assert (sample.batch, sample.session) == (batch, session)


@pytest.mark.django_db
def test_settle_conflict_keeps_both_quantities(org, actor, queue):
    line = DeliveryLineFactory(
        delivery=DeliveryFactory(org=org), qty_received=Decimal("10"), qty_invoiced=Decimal("12")
    )
    assert line in queue.open_conflicts()
    ReceivingService(org=org, actor=actor).settle_conflict(
        line, qty_settled=Decimal("11"), note="Cân lại"
    )
    line.refresh_from_db()
    assert line not in queue.open_conflicts()
    assert (line.qty_received, line.qty_invoiced) == (Decimal("10"), Decimal("12"))
    assert (line.qty_settled, line.settle_note) == (Decimal("11"), "Cân lại")


@pytest.mark.django_db
def test_dismiss_duplicate(org, actor, queue):
    delivery = _flagged_delivery(org)
    lot = DeliveryLineFactory(delivery=delivery, lot__org=org).lot
    ReceivingService(org=org, actor=actor).dismiss_duplicate(delivery, note="Hai chuyến")
    delivery.refresh_from_db()
    lot.refresh_from_db()
    assert delivery not in queue.flagged_duplicates()
    assert delivery.state == DeliveryState.DUPLICATE_DISMISSED
    assert lot.status == LotStatus.AVAILABLE


@pytest.mark.django_db
def test_merge_duplicate_discards_lots(org, actor, queue):
    delivery = _flagged_delivery(org)
    lot = DeliveryLineFactory(delivery=delivery, lot__org=org).lot
    ReceivingService(org=org, actor=actor).merge_duplicate(delivery, note="Nhập hai lần")
    delivery.refresh_from_db()
    lot.refresh_from_db()
    assert delivery not in queue.flagged_duplicates()
    assert delivery.state == DeliveryState.DUPLICATE_MERGED
    assert lot.status == LotStatus.DISCARDED


@pytest.mark.django_db
def test_merge_refuses_used_lot(org, actor, queue):
    delivery = _flagged_delivery(org)
    lot = DeliveryLineFactory(delivery=delivery, lot__org=org).lot
    BatchLotUseFactory(batch=BatchFactory(org=org), lot=lot)
    with pytest.raises(DomainError):
        ReceivingService(org=org, actor=actor).merge_duplicate(delivery, note="x")
    delivery.refresh_from_db()
    lot.refresh_from_db()
    assert delivery in queue.flagged_duplicates()
    assert lot.status == LotStatus.AVAILABLE


@pytest.mark.django_db
def test_link_meal_clears_exception(org, actor, queue):
    meal, batch = MealFactory(org=org), BatchFactory(org=org)
    assert meal in queue.meals_without_batch()
    BatchService(org=org, actor=actor).link_meal(meal, batches=[batch])
    assert meal not in queue.meals_without_batch()
    assert MealBatch.objects.filter(meal=meal, batch=batch).exists()


@pytest.mark.django_db
def test_correct_counts_clears_mismatch(org, actor, queue):
    session = SessionFactory(org=org, headcount=100, roster_count=60)
    assert session in queue.headcount_mismatches()
    SessionService(org=org, actor=actor).correct_counts(
        session, headcount=61, roster_count=60, note="Đếm lại"
    )
    assert session not in queue.headcount_mismatches()
    entry = AuditEntry.objects.get(org=org, action="session.correct_counts")
    assert "100" in entry.detail
    assert "60" in entry.detail
