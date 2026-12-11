"""The trace service against the seed data and the golden file of the old engine."""

import json
from pathlib import Path

import pytest

from kitchentrace.core.enums import Provenance
from kitchentrace.core.models import CrossOrgLink
from kitchentrace.lineage.graph import NodeKind
from kitchentrace.lineage.presenters import HopTable
from kitchentrace.lineage.service import TraceService
from kitchentrace.operations.models import Lot, Meal, ServingSession
from tests.factories import (
    BatchFactory,
    BatchLotUseFactory,
    LotFactory,
    MealBatchFactory,
    SessionFactory,
    SessionMealFactory,
)

GOLDEN = json.loads((Path(__file__).resolve().parent.parent / "golden" / "traces.json").read_text())
FINDING_KINDS = {"batch", "delivery", "supplier"}


def rows_without_gaps(result):
    return {
        (row.kind.value, int(row.id), row.provenance.value)
        for row in HopTable(result).rows()
        if row.kind != NodeKind.GAP
    }


def golden(section, root):
    return {tuple(row) for row in GOLDEN[section][root]}


@pytest.mark.django_db
@pytest.mark.parametrize("lot_id", list(GOLDEN["forward"]))
def test_forward_matches_golden(seeded, lot_id):
    lot = Lot.objects.get(pk=lot_id)
    result = TraceService(seeded).forward([lot])
    assert rows_without_gaps(result) == golden("forward", lot_id)


BACKWARD_ROOTS = [("backward_session", i) for i in GOLDEN["backward_session"]] + [
    ("backward_meal", i) for i in GOLDEN["backward_meal"]
]


def backward_result(org, section, root_id):
    service = TraceService(org)
    if section == "backward_session":
        return service.backward(sessions=[ServingSession.objects.get(pk=root_id)])
    return service.backward(meals=[Meal.objects.get(pk=root_id)])


@pytest.mark.django_db
@pytest.mark.parametrize(("section", "root_id"), BACKWARD_ROOTS)
def test_backward_matches_golden(seeded, section, root_id):
    rows = rows_without_gaps(backward_result(seeded, section, root_id))
    assert golden(section, root_id) <= rows
    assert {kind for kind, _, _ in rows - golden(section, root_id)} <= FINDING_KINDS


@pytest.mark.django_db
@pytest.mark.parametrize(("section", "root_id"), BACKWARD_ROOTS)
def test_backward_gap_count_matches_golden(seeded, section, root_id):
    table = HopTable(backward_result(seeded, section, root_id))
    gaps = [row for row in table.rows() if row.kind == NodeKind.GAP]
    assert len(gaps) == GOLDEN["gap_counts"][section][root_id]


@pytest.mark.django_db
def test_forward_uses_at_most_6_queries(seeded, django_assert_max_num_queries):
    pork = Lot.objects.get(proxy_code="LOT-HP-0610-A")
    with django_assert_max_num_queries(6):
        TraceService(seeded).forward([pork])


@pytest.mark.django_db
def test_backward_uses_at_most_6_queries(seeded, django_assert_max_num_queries):
    session = ServingSession.objects.get(roster_ref="R-D1")
    with django_assert_max_num_queries(6):
        TraceService(seeded).backward(sessions=[session])


@pytest.mark.django_db
def test_trace_refuses_other_org(org, other_org):
    foreign_lot = LotFactory(org=other_org)
    foreign_session = SessionFactory(org=other_org)
    with pytest.raises(CrossOrgLink):
        TraceService(org).forward([foreign_lot])
    with pytest.raises(CrossOrgLink):
        TraceService(org).backward(sessions=[foreign_session])


@pytest.mark.django_db
def test_exposure_sums_headcount(seeded):
    pork = Lot.objects.get(proxy_code="LOT-HP-0610-A")
    result = TraceService(seeded).forward([pork])
    exposure = result.exposure
    sessions = ServingSession.objects.filter(pk__in=exposure.session_ids)
    assert exposure.session_ids
    assert exposure.headcount == sum(s.headcount for s in sessions)


@pytest.mark.django_db
def test_multi_root_trace_is_a_union(seeded):
    service = TraceService(seeded)
    lots = list(Lot.objects.filter(org=seeded).order_by("pk")[:2])
    one = service.forward([lots[0]])
    two = service.forward([lots[1]])
    both = service.forward(lots)
    assert len(both.roots) == 2
    assert {n.key for n in both.graph.nodes} == {n.key for n in one.graph.nodes} | {
        n.key for n in two.graph.nodes
    }
    assert both.exposure.session_ids == tuple(
        sorted(set(one.exposure.session_ids) | set(two.exposure.session_ids))
    )


@pytest.mark.django_db
def test_two_delivery_lines_of_a_lot_show_two_deliveries(org):
    from tests.factories import DeliveryFactory, DeliveryLineFactory

    lot = LotFactory(org=org)
    for _ in range(2):
        DeliveryLineFactory(delivery=DeliveryFactory(org=org), lot=lot)
    batch = BatchFactory(org=org)
    BatchLotUseFactory(batch=batch, lot=lot)
    meal = MealBatchFactory(batch=batch, meal__org=org).meal
    session = SessionFactory(org=org)
    SessionMealFactory(session=session, meal=meal)
    result = TraceService(org).backward(sessions=[session])
    assert len(result.graph.nodes_of(NodeKind.DELIVERY)) == 2


@pytest.mark.django_db
def test_csv_rows_match_the_hop_table(seeded):
    import io

    pork = Lot.objects.get(proxy_code="LOT-HP-0610-A")
    table = HopTable(TraceService(seeded).forward([pork]))
    out = io.StringIO()
    table.write_csv(out)
    lines = out.getvalue().splitlines()
    assert lines[0] == "hop_type,id,label,provenance,basis"
    assert len(lines) == len(table.rows()) + 1
    assert Provenance.MISSING in {row.provenance for row in table.unresolved()}
