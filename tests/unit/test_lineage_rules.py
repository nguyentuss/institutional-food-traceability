from datetime import date, datetime

import pytest

from kitchentrace.core.enums import DeliveryState, Provenance
from kitchentrace.lineage.builder import (
    BatchRow,
    DeliveryLineRow,
    DeliveryRow,
    LotRow,
    LotUseRow,
    SessionRow,
)
from kitchentrace.lineage.rules import ProvenanceRules as Rules

P = Provenance
NOW = datetime(2026, 6, 10, 8, 0)


def lot(supplier_code=True):
    return LotRow(1, "L-1", supplier_code, "Thịt heo")


def use(provenance=P.CONFIRMED, basis=""):
    return LotUseRow(lot_id=1, batch_id=1, provenance=provenance, basis=basis)


def batch(late=False):
    return BatchRow(1, "Canh", "Bếp", NOW, late)


def session(roster="R-1", mismatch=False):
    return SessionRow(1, "Điểm A", date(2026, 6, 10), "trưa", 100, roster, mismatch)


def delivery(state=DeliveryState.RECEIVED):
    return DeliveryRow(1, "HD-1", NOW, state, 1, "NCC")


def line(conflict=False, state=DeliveryState.RECEIVED):
    return DeliveryLineRow(1, 1, delivery(state), conflict)


def test_lot_node_with_supplier_code():
    assert Rules.lot_node(lot()) == (P.CONFIRMED, "supplier lot")


def test_lot_node_without_supplier_code():
    assert Rules.lot_node(lot(False)) == (P.MISSING, "proxy (no supplier lot)")


def test_lot_to_batch_copies_the_use():
    assert Rules.lot_to_batch(use(P.PROBABLE, "ghi bù"), lot()) == (P.PROBABLE, "ghi bù")


def test_batch_to_meal_late_is_probable():
    assert Rules.batch_to_meal(batch(True)).provenance == P.PROBABLE


def test_batch_to_meal_on_time_is_confirmed():
    assert Rules.batch_to_meal(batch()).provenance == P.CONFIRMED


def test_meal_to_session_mismatch_is_uncertain():
    assert Rules.meal_to_session(session(mismatch=True)).provenance == P.UNCERTAIN


def test_meal_to_session_is_confirmed():
    assert Rules.meal_to_session(session()).provenance == P.CONFIRMED


def test_session_to_group_without_roster_is_missing():
    assert Rules.session_to_group(session(roster="")).provenance == P.MISSING


def test_session_to_group_with_roster_follows_the_session():
    assert Rules.session_to_group(session()).provenance == P.CONFIRMED
    assert Rules.session_to_group(session(mismatch=True)).provenance == P.UNCERTAIN


@pytest.mark.parametrize(
    ("use_provenance", "has_code", "late", "expected"),
    [
        (P.UNCERTAIN, True, True, P.UNCERTAIN),
        (P.CONFIRMED, False, False, P.MISSING),
        (P.CONFIRMED, False, True, P.MISSING),
        (P.CONFIRMED, True, True, P.PROBABLE),
        (P.CONFIRMED, True, False, P.CONFIRMED),
    ],
)
def test_lot_backward_verdict_follows_use_code_and_lateness(
    use_provenance, has_code, late, expected
):
    verdict = Rules.lot_backward(use(use_provenance), lot(has_code), batch(late))
    assert verdict.provenance == expected


def test_lot_backward_basis_has_a_default():
    assert Rules.lot_backward(use(), lot(), batch()).basis == "batch use"
    assert Rules.lot_backward(use(basis="phiếu xuất"), lot(), batch()).basis == "phiếu xuất"


def test_lot_to_delivery_open_conflict_is_conflicting():
    verdict = Rules.lot_to_delivery(line(conflict=True), delivery())
    assert verdict == (P.CONFLICTING, "invoice HD-1")


def test_lot_to_delivery_flagged_duplicate_is_conflicting():
    flagged = delivery(DeliveryState.DUPLICATE_FLAGGED)
    assert Rules.lot_to_delivery(line(), flagged).provenance == P.CONFLICTING


def test_lot_to_delivery_is_confirmed():
    assert Rules.lot_to_delivery(line(), delivery()).provenance == P.CONFIRMED


def test_supplier_node_is_confirmed_from_the_delivery():
    assert Rules.supplier_node() == (P.CONFIRMED, "delivery source")
