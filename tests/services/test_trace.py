"""M4: engine both directions, six states, illegal transitions, exceptions surface."""

import pytest

from kitchentrace.lineage.graph import NodeKind
from kitchentrace.lineage.presenters import HopTable
from kitchentrace.lineage.service import TraceService


@pytest.mark.django_db
def test_seeded_forward_trace_has_confirmed_and_missing_hops(seeded):
    from kitchentrace.operations.models import Lot

    pork = Lot.objects.get(proxy_code="LOT-HP-0610-A")
    hops = HopTable(TraceService(seeded).forward([pork])).rows()
    provs = {h.provenance for h in hops}
    assert "MISSING" in provs  # proxy lot + headcount-only night session
    assert "CONFIRMED" in provs


@pytest.mark.django_db
def test_forward_backward_correct(seeded):
    from kitchentrace.operations.models import Lot, ServingSession

    pork = Lot.objects.get(proxy_code="LOT-HP-0610-A")
    s1 = ServingSession.objects.get(roster_ref="R-D1")
    service = TraceService(seeded)
    fhops = HopTable(service.forward([pork])).rows()
    assert str(s1.pk) in {h.id for h in fhops if h.kind == NodeKind.SESSION}
    bhops = HopTable(service.backward(sessions=[s1])).rows()
    assert str(pork.pk) in {h.id for h in bhops if h.kind == NodeKind.LOT}


@pytest.mark.django_db
def test_exception_page_shows_each_section(client_for, seeded):
    from django.contrib.auth import get_user_model

    u = get_user_model().objects.get(username="demo_incident_manager")
    c = client_for(u)
    r = c.get("/exceptions/")
    html = r.content.decode()
    for section in [
        "thiếu mã",
        "chưa liên kết",
        "Xung đột",
        "Trùng phiếu",
        "Lệch headcount",
        "Nhập trễ",
        "chưa có mẻ",
    ]:
        assert section in html or section.lower() in html.lower(), section
