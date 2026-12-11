"""M2: proxy, rejection, duplicate warning, conflict preservation."""

import pytest
import time_machine

from kitchentrace.core.enums import Role
from kitchentrace.operations.models import Delivery, DeliveryLine
from tests.factories import SupplierFactory
from tests.views.delivery_post import delivery_data


@pytest.mark.django_db
def test_delivery_with_proxy_and_rejection(org, member, client_for):
    s = SupplierFactory(org=org, canonical_name="NCC Test")
    c = client_for(member(Role.KITCHEN_STAFF))
    r = c.post(
        "/receiving/new/",
        delivery_data(
            s,
            [
                {"product_name": "Rau", "qty_received": "10"},
                {"product_name": "Cải", "qty_received": "5"},
            ],
            invoice_ref="HD-1",
        ),
    )
    assert r.status_code == 302
    d = Delivery.objects.get(org=org, invoice_ref="HD-1")
    assert d.lines.count() == 2
    for line in d.lines.all():
        assert line.lot is not None
        assert line.lot.proxy_code  # NULL external legal -> proxy
        assert line.lot.external_code is None
    # rejection first-class
    line = d.lines.first()
    line.rejected = True
    line.reject_reason = "héo"
    line.save()
    assert DeliveryLine.objects.filter(rejected=True).exists()


@pytest.mark.django_db
def test_duplicate_warning_and_conflict(org, member, client_for):
    s = SupplierFactory(org=org, canonical_name="NCC Dup")
    c = client_for(member(Role.KITCHEN_STAFF))
    rice = [{"product_name": "Gạo", "qty_received": "10"}]
    c.post("/receiving/new/", delivery_data(s, rice, invoice_ref="HD-A"))
    c.post("/receiving/new/", delivery_data(s, rice, invoice_ref="HD-A2"))
    d2 = Delivery.objects.filter(org=org, invoice_ref="HD-A2").first()
    assert d2 is not None
    assert d2.state == "DUPLICATE_FLAGGED"
    # conflicting quantities preserved as two values
    l1 = Delivery.objects.get(org=org, invoice_ref="HD-A").lines.first()
    l1.qty_invoiced = l1.qty_received + 5
    l1.save()
    assert DeliveryLine.objects.open_conflicts().exists()


@pytest.mark.django_db
def test_duplicate_flag_at_0610_local(org, member, client_for):
    s = SupplierFactory(org=org, canonical_name="NCC Local")
    c = client_for(member(Role.KITCHEN_STAFF))
    with time_machine.travel("2026-03-10 23:10 +0000", tick=False):
        for ref in ("HD-L1", "HD-L2"):
            c.post(
                "/receiving/new/",
                delivery_data(s, [{"product_name": "Gạo", "qty_received": "10"}], invoice_ref=ref),
            )
    flagged = Delivery.objects.filter(org=org, state="DUPLICATE_FLAGGED")
    assert [d.invoice_ref for d in flagged] == ["HD-L2"]
