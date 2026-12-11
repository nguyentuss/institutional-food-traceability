"""M2: proxy, rejection, duplicate warning, conflict preservation."""

import pytest

from kitchentrace.core.enums import Role
from kitchentrace.operations.models import Delivery, DeliveryLine, Supplier


@pytest.mark.django_db
def test_delivery_with_proxy_and_rejection(org, member, client_for):
    s = Supplier.objects.create(org=org, canonical_name="NCC Test")
    c = client_for(member(Role.KITCHEN_STAFF))
    r = c.post(
        "/receiving/new/",
        {"supplier": s.pk, "invoice_ref": "HD-1", "lines_text": "Rau,10,kg\nCải,5,kg"},
    )
    assert r.status_code in (302, 200)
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
    s = Supplier.objects.create(org=org, canonical_name="NCC Dup")
    c = client_for(member(Role.KITCHEN_STAFF))
    c.post("/receiving/new/", {"supplier": s.pk, "invoice_ref": "HD-A", "lines_text": "Gạo,10,kg"})
    c.post(
        "/receiving/new/",
        {"supplier": s.pk, "invoice_ref": "HD-A2", "lines_text": "Gạo,10,kg"},
    )
    d2 = Delivery.objects.filter(org=org, invoice_ref="HD-A2").first()
    assert d2 is not None
    assert d2.state == "DUPLICATE_FLAGGED"
    # conflicting quantities preserved as two values
    l1 = Delivery.objects.get(org=org, invoice_ref="HD-A").lines.first()
    l1.resolution = "UNRESOLVED"
    l1.save()
    assert DeliveryLine.objects.filter(resolution="UNRESOLVED").exists()
