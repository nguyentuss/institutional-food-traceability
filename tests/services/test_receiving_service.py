from decimal import Decimal

import pytest
import time_machine
from django.db import IntegrityError
from django.utils import timezone

from kitchentrace.core.enums import DeliveryState, Role
from kitchentrace.evidence.models import AuditEntry
from kitchentrace.operations.models import Delivery, DeliveryLine, Lot
from kitchentrace.operations.services import DeliveryLineInput, ReceivingService
from tests.factories import SupplierFactory


@pytest.fixture
def service(org, member):
    return ReceivingService(org=org, actor=member(Role.STOREKEEPER))


@pytest.fixture
def supplier(org):
    return SupplierFactory(org=org)


def _lines(*rows):
    return [DeliveryLineInput(name, Decimal(qty), unit) for name, qty, unit in rows]


@pytest.mark.django_db
def test_record_delivery_creates_lots_and_audit(service, supplier, org):
    delivery = service.record_delivery(
        supplier=supplier,
        invoice_ref="HD-1",
        lines=_lines(("Rau", "10", "kg"), ("Cải", "5", "kg")),
    )
    assert delivery.lines.count() == 2
    assert Lot.objects.filter(org=org).count() == 2
    entry = AuditEntry.objects.get(org=org)
    assert (entry.action, entry.object_type, entry.object_id) == (
        "delivery.create",
        "delivery",
        str(delivery.pk),
    )
    assert delivery.receiver == service.actor


@pytest.mark.django_db
def test_rejected_row_creates_no_lot(service, supplier, org):
    rejected = DeliveryLineInput("Cá", Decimal(3), rejected=True, reject_reason="ươn")
    accepted = DeliveryLineInput("Rau", Decimal(10))
    delivery = service.record_delivery(
        supplier=supplier, invoice_ref="", lines=[rejected, accepted]
    )
    by_name = {line.product.name: line for line in delivery.lines.select_related("product")}
    assert by_name["Cá"].rejected
    assert by_name["Cá"].lot is None
    assert by_name["Rau"].lot is not None
    assert Lot.objects.filter(org=org).count() == 1


@pytest.mark.django_db
def test_line_without_lot_code_gets_proxy_code(service, supplier):
    with_code = DeliveryLineInput("Gạo", Decimal(20), lot_code="NCC-77")
    without = DeliveryLineInput("Rau", Decimal(10))
    delivery = service.record_delivery(
        supplier=supplier, invoice_ref="", lines=[with_code, without]
    )
    lots = {line.product.name: line.lot for line in delivery.lines.select_related("lot", "product")}
    assert lots["Rau"].proxy_code
    assert lots["Rau"].external_code is None
    assert lots["Gạo"].external_code == "NCC-77"
    assert lots["Gạo"].proxy_code is None


@pytest.mark.django_db
def test_find_duplicate_needs_equal_lines(service, supplier):
    first = service.record_delivery(
        supplier=supplier, invoice_ref="A", lines=_lines(("Gạo", "10", "kg"), ("Rau", "2", "kg"))
    )
    today = timezone.localdate(first.received_at)
    same_in_other_order = _lines(("rau", "2", "kg"), ("Gạo", "10", "kg"))
    assert (
        service.find_duplicate(supplier=supplier, received_on=today, lines=same_in_other_order)
        == first
    )
    other_quantity = _lines(("Gạo", "11", "kg"), ("Rau", "2", "kg"))
    assert (
        service.find_duplicate(supplier=supplier, received_on=today, lines=other_quantity) is None
    )


@pytest.mark.django_db
def test_second_equal_delivery_is_flagged_on_one_local_date(service, supplier):
    with time_machine.travel("2026-03-10 23:10 +0000", tick=False):
        first = service.record_delivery(
            supplier=supplier, invoice_ref="A", lines=_lines(("Gạo", "10", "kg"))
        )
        second = service.record_delivery(
            supplier=supplier, invoice_ref="B", lines=_lines(("Gạo", "10", "kg"))
        )
    assert first.state == DeliveryState.RECEIVED
    assert second.state == DeliveryState.DUPLICATE_FLAGGED
    assert second.duplicate_of == first


@pytest.mark.django_db
def test_record_delivery_rolls_back_on_error(service, supplier, org):
    lines = _lines(("Rau", "10", "kg"), ("Cải", "-1", "kg"))
    with pytest.raises(IntegrityError):
        service.record_delivery(supplier=supplier, invoice_ref="X", lines=lines)
    assert not Delivery.objects.filter(org=org).exists()
    assert not Lot.objects.filter(org=org).exists()
    assert not DeliveryLine.objects.for_org(org).exists()
    assert not AuditEntry.objects.filter(org=org).exists()
