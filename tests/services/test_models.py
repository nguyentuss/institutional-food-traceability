from datetime import date
from decimal import Decimal

import pytest
import time_machine
from django.db import IntegrityError, transaction

from kitchentrace.core.models import CrossOrgLink
from kitchentrace.operations.models import DeliveryLine, Lot
from tests.factories import (
    BatchFactory,
    BatchLotUseFactory,
    DeliveryLineFactory,
    HoldFactory,
    IncidentFactory,
    LotFactory,
    MealFactory,
    ProductFactory,
    SupplierFactory,
)


def test_lot_needs_a_code(org):
    with pytest.raises(IntegrityError), transaction.atomic():
        LotFactory(org=org, external_code=None, proxy_code=None)


def test_lot_code_and_supplier_code(org):
    with_code = LotFactory(org=org, external_code="EXT-1")
    proxy_only = LotFactory(org=org, external_code=None, proxy_code="PROXY-1")
    assert with_code.code == "EXT-1"
    assert with_code.has_supplier_code is True
    assert proxy_only.code == "PROXY-1"
    assert proxy_only.has_supplier_code is False


def test_hold_refuses_two_scopes(org):
    batch = BatchFactory(org=org)
    with pytest.raises(IntegrityError), transaction.atomic():
        HoldFactory(org=org, scope_batch=batch)


def test_hold_needs_scope_or_note(org):
    with pytest.raises(IntegrityError), transaction.atomic():
        HoldFactory(org=org, scope_lot=None, scope_note="")


def test_hold_scope_kind_names_the_lot_or_the_note(org):
    assert HoldFactory(org=org).scope_kind == "LOT"
    note = HoldFactory(org=org, scope_lot=None, scope_note="Kho lạnh")
    assert note.scope_kind == "NOTE"


def test_line_conflict_is_open_until_settled(org):
    line = DeliveryLineFactory(
        delivery__org=org, qty_received=Decimal("10"), qty_invoiced=Decimal("15")
    )
    assert line.has_open_conflict is True
    line.qty_settled = Decimal("10")
    line.save()
    assert line.has_open_conflict is False


def test_open_conflicts_queryset(org):
    open_line = DeliveryLineFactory(
        delivery__org=org, qty_received=Decimal("10"), qty_invoiced=Decimal("15")
    )
    DeliveryLineFactory(delivery__org=org, qty_received=Decimal("10"), qty_invoiced=Decimal("10"))
    DeliveryLineFactory(
        delivery__org=org,
        qty_received=Decimal("10"),
        qty_invoiced=Decimal("15"),
        qty_settled=Decimal("12"),
    )
    DeliveryLineFactory(delivery__org=org, qty_received=Decimal("10"))
    assert list(DeliveryLine.objects.for_org(org).open_conflicts()) == [open_line]


def test_cross_org_key_raises(org, other_org):
    foreign_supplier = SupplierFactory(org=other_org)
    with pytest.raises(CrossOrgLink):
        Lot.objects.create(
            org=org,
            supplier=foreign_supplier,
            product=ProductFactory(org=org),
            external_code="X-1",
        )


def test_cross_org_child_raises(org, other_org):
    batch = BatchFactory(org=org)
    foreign_lot = LotFactory(org=other_org)
    with pytest.raises(CrossOrgLink):
        BatchLotUseFactory(batch=batch, lot=foreign_lot)


def test_cross_org_relation_raises(org, other_org):
    incident = IncidentFactory(org=org)
    with pytest.raises(CrossOrgLink), transaction.atomic():
        incident.suspect_lots.add(LotFactory(org=other_org))
    assert incident.suspect_lots.count() == 0


def test_same_org_relation_is_added(org):
    incident = IncidentFactory(org=org)
    lot = LotFactory(org=org)
    incident.suspect_lots.add(lot)
    assert list(incident.suspect_lots.all()) == [lot]


@pytest.mark.django_db
def test_meal_date_default_is_local_date(org):
    with time_machine.travel("2026-03-10 23:30 +0000", tick=False):
        meal = MealFactory(org=org)
    assert meal.date == date(2026, 3, 11)
