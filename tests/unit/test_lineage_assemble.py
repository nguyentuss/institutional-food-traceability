from datetime import date, datetime

from hypothesis import given
from hypothesis import strategies as st

from kitchentrace.core.enums import DeliveryState, Provenance
from kitchentrace.lineage.builder import (
    BatchRow,
    DeliveryLineRow,
    DeliveryRow,
    LineageRows,
    LotRow,
    LotUseRow,
    MealBatchRow,
    MealRow,
    SessionMealRow,
    SessionRow,
    assemble_backward,
    assemble_forward,
)
from kitchentrace.lineage.graph import NodeKey, NodeKind

NOW = datetime(2026, 6, 10, 8, 0)
TODAY = date(2026, 6, 10)


def key(kind, ident):
    return NodeKey(kind, str(ident))


def lot_row(ident=1, code="L-1", supplier=True):
    return LotRow(ident, code, supplier, "Thịt heo")


def batch_row(ident=1, dish="Canh", late=False):
    return BatchRow(ident, dish, "Bếp", NOW, late)


def meal_row(ident=1, name="Trưa"):
    return MealRow(ident, name, TODAY)


def session_row(ident=1, roster="R-1"):
    return SessionRow(ident, "Điểm A", TODAY, "trưa", 100, roster)


def delivery_line(ident=1, lot_id=1, delivery_id=1):
    delivery = DeliveryRow(delivery_id, f"HD-{delivery_id}", NOW, DeliveryState.RECEIVED, 1, "NCC")
    return DeliveryLineRow(ident, lot_id, delivery)


def chain():
    """One lot, one batch, one meal, one session, and one delivery line."""
    return LineageRows(
        lots=(lot_row(),),
        lot_uses=(LotUseRow(1, 1),),
        batches=(batch_row(),),
        meal_batches=(MealBatchRow(1, 1),),
        meals=(meal_row(),),
        session_meals=(SessionMealRow(1, 1),),
        sessions=(session_row(),),
        delivery_lines=(delivery_line(),),
    )


def gap_labels(graph):
    return {node.label for node in graph.gaps()}


def test_forward_chain_has_no_gap():
    graph = assemble_forward(chain(), [1])
    assert graph.gaps() == []
    kinds = {node.key.kind for node in graph.nodes}
    assert kinds == {
        NodeKind.LOT,
        NodeKind.BATCH,
        NodeKind.MEAL,
        NodeKind.SESSION,
        NodeKind.GROUP,
    }


def test_backward_chain_has_no_gap():
    graph = assemble_backward(chain(), sessions=[1])
    assert graph.gaps() == []
    assert graph.nodes_of(NodeKind.SUPPLIER)
    assert graph.nodes_of(NodeKind.DELIVERY)


def test_backward_session_without_meal_gives_a_gap():
    rows = LineageRows(sessions=(session_row(),))
    graph = assemble_backward(rows, sessions=[1])
    assert gap_labels(graph) == {"no meals bound"}
    assert graph.gaps()[0].provenance == Provenance.MISSING


def test_backward_meal_without_batch_gives_a_gap():
    rows = LineageRows(meals=(meal_row(name="Cơm"),))
    graph = assemble_backward(rows, meals=[1])
    assert gap_labels(graph) == {"meal Cơm has no batches"}


def test_backward_batch_without_lot_gives_a_gap():
    rows = LineageRows(
        batches=(batch_row(dish="Canh"),),
        meal_batches=(MealBatchRow(1, 1),),
        meals=(meal_row(),),
    )
    graph = assemble_backward(rows, meals=[1])
    assert gap_labels(graph) == {"batch Canh has no lots"}


def test_backward_lot_without_delivery_gives_a_gap():
    rows = chain()
    rows = LineageRows(**{**rows.__dict__, "delivery_lines": ()})
    graph = assemble_backward(rows, sessions=[1])
    assert gap_labels(graph) == {"lot L-1 has no delivery"}


def test_forward_batch_without_meal_gives_a_gap():
    rows = LineageRows(
        lots=(lot_row(),), lot_uses=(LotUseRow(1, 1),), batches=(batch_row(dish="Canh"),)
    )
    graph = assemble_forward(rows, [1])
    assert gap_labels(graph) == {"batch Canh is in no meal"}


def test_forward_meal_without_session_gives_a_gap():
    rows = LineageRows(
        lots=(lot_row(),),
        lot_uses=(LotUseRow(1, 1),),
        batches=(batch_row(),),
        meal_batches=(MealBatchRow(1, 1),),
        meals=(meal_row(name="Cơm"),),
    )
    graph = assemble_forward(rows, [1])
    assert gap_labels(graph) == {"meal Cơm has no session"}


def test_session_without_roster_gives_missing_group():
    rows = LineageRows(**{**chain().__dict__, "sessions": (session_row(roster=""),)})
    graph = assemble_forward(rows, [1])
    (edge,) = graph.parents(key(NodeKind.GROUP, 1))
    assert edge.provenance == Provenance.MISSING


def test_shared_meal_is_one_node():
    rows = LineageRows(
        lots=(lot_row(),),
        lot_uses=(LotUseRow(1, 1), LotUseRow(1, 2)),
        batches=(batch_row(1), batch_row(2, dish="Xào")),
        meal_batches=(MealBatchRow(1, 1), MealBatchRow(1, 2)),
        meals=(meal_row(),),
        session_meals=(SessionMealRow(1, 1),),
        sessions=(session_row(),),
    )
    graph = assemble_forward(rows, [1])
    meal = key(NodeKind.MEAL, 1)
    assert len(graph.nodes_of(NodeKind.MEAL)) == 1
    assert len(graph.parents(meal)) == 2


def test_lot_with_two_delivery_lines_gives_two_delivery_edges():
    rows = LineageRows(
        **{**chain().__dict__, "delivery_lines": (delivery_line(1, 1, 1), delivery_line(2, 1, 2))}
    )
    graph = assemble_backward(rows, sessions=[1])
    assert len(graph.parents(key(NodeKind.LOT, 1))) == 2


ids = st.integers(min_value=1, max_value=6)
small = {"max_size": 6, "unique": True}


@st.composite
def lineage_rows(draw):
    def pairs():
        return draw(st.lists(st.tuples(ids, ids), **small))

    return LineageRows(
        lots=tuple(lot_row(i, f"L-{i}", i % 2 == 0) for i in draw(st.lists(ids, **small))),
        lot_uses=tuple(LotUseRow(a, b) for a, b in pairs()),
        batches=tuple(batch_row(i, late=i % 3 == 0) for i in draw(st.lists(ids, **small))),
        meal_batches=tuple(MealBatchRow(a, b) for a, b in pairs()),
        meals=tuple(meal_row(i) for i in draw(st.lists(ids, **small))),
        session_meals=tuple(SessionMealRow(a, b) for a, b in pairs()),
        sessions=tuple(session_row(i, "" if i % 2 else "R") for i in draw(st.lists(ids, **small))),
        delivery_lines=tuple(
            delivery_line(n, lot_id, lot_id)
            for n, lot_id in enumerate(draw(st.lists(ids, max_size=6)), start=1)
        ),
    )


@given(lineage_rows())
def test_each_edge_has_both_nodes(rows):
    for graph in (
        assemble_forward(rows, [lot.id for lot in rows.lots]),
        assemble_backward(
            rows,
            sessions=[s.id for s in rows.sessions],
            meals=[m.id for m in rows.meals],
        ),
    ):
        nodes = {node.key for node in graph.nodes}
        for edge in graph.edges:
            assert edge.source in nodes
            assert edge.target in nodes


@given(lineage_rows())
def test_forward_and_backward_agree(rows):
    for lot in rows.lots:
        forward = assemble_forward(rows, [lot.id])
        for session in rows.sessions:
            backward = assemble_backward(rows, sessions=[session.id])
            assert (key(NodeKind.SESSION, session.id) in forward) == (
                key(NodeKind.LOT, lot.id) in backward
            )
