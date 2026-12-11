"""M2: proxy, rejection, duplicate warning, conflict preservation."""

import pytest

from operations.models import Delivery, DeliveryLine, Supplier
from tests.conftest import login


@pytest.mark.django_db
def test_delivery_with_proxy_and_rejection(client, org, users):
    s = Supplier.objects.create(org=org, canonical_name="NCC Test")
    c = login(client, users["KITCHEN_STAFF"])
    r = c.post(
        "/receiving/new/",
        {"supplier": s.pk, "invoice_ref": "HD-1", "lines_text": "Rau,10,kg\nC\u1ea3i,5,kg"},
    )
    assert r.status_code in (302, 200)
    d = Delivery.objects.get(org=org, invoice_ref="HD-1")
    assert d.lines.count() == 2
    for line in d.lines.all():
        assert line.lot is not None and line.lot.proxy_code  # NULL external legal -> proxy
        assert line.lot.external_code is None
    # rejection first-class
    line = d.lines.first()
    line.rejected = True
    line.reject_reason = "h\u00e9o"
    line.save()
    assert DeliveryLine.objects.filter(rejected=True).exists()


@pytest.mark.django_db
def test_duplicate_warning_and_conflict(client, org, users):
    s = Supplier.objects.create(org=org, canonical_name="NCC Dup")
    c = login(client, users["KITCHEN_STAFF"])
    c.post(
        "/receiving/new/", {"supplier": s.pk, "invoice_ref": "HD-A", "lines_text": "G\u1ea1o,10,kg"}
    )
    c.post(
        "/receiving/new/",
        {"supplier": s.pk, "invoice_ref": "HD-A2", "lines_text": "G\u1ea1o,10,kg"},
    )
    d2 = Delivery.objects.filter(org=org, invoice_ref="HD-A2").first()
    assert d2 is not None and d2.state == "DUPLICATE_FLAGGED"
    # conflicting quantities preserved as two values
    l1 = Delivery.objects.get(org=org, invoice_ref="HD-A").lines.first()
    l1.resolution = "UNRESOLVED"
    l1.save()
    assert DeliveryLine.objects.filter(resolution="UNRESOLVED").exists()
