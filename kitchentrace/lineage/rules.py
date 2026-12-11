"""The one place that sets provenance in a trace. Each method is a pure function of plain rows."""

from typing import TYPE_CHECKING, NamedTuple

from kitchentrace.core.enums import DeliveryState, Provenance

if TYPE_CHECKING:
    from kitchentrace.lineage.builder import (
        BatchRow,
        DeliveryLineRow,
        DeliveryRow,
        LotRow,
        LotUseRow,
        SessionRow,
    )


class Verdict(NamedTuple):
    provenance: Provenance
    basis: str


class ProvenanceRules:
    @staticmethod
    def lot_node(lot: "LotRow") -> Verdict:
        if lot.has_supplier_code:
            return Verdict(Provenance.CONFIRMED, "supplier lot")
        return Verdict(Provenance.MISSING, "proxy (no supplier lot)")

    @staticmethod
    def lot_to_batch(use: "LotUseRow", lot: "LotRow") -> Verdict:
        return Verdict(Provenance(use.provenance), use.basis)

    @staticmethod
    def batch_to_meal(batch: "BatchRow") -> Verdict:
        provenance = Provenance.PROBABLE if batch.entered_late else Provenance.CONFIRMED
        return Verdict(provenance, f"batch {batch.dish} in meal")

    @staticmethod
    def meal_to_session(session: "SessionRow") -> Verdict:
        provenance = Provenance.UNCERTAIN if session.headcount_mismatch else Provenance.CONFIRMED
        return Verdict(provenance, "meal served")

    @classmethod
    def session_to_group(cls, session: "SessionRow") -> Verdict:
        if not session.roster_ref:
            return Verdict(Provenance.MISSING, "headcount-only, no roster")
        return Verdict(cls.meal_to_session(session).provenance, "roster link")

    @classmethod
    def lot_backward(cls, use: "LotUseRow", lot: "LotRow", batch: "BatchRow") -> Verdict:
        provenance = Provenance(use.provenance)
        if provenance == Provenance.CONFIRMED:
            provenance = cls.lot_node(lot).provenance
        if batch.entered_late and provenance == Provenance.CONFIRMED:
            provenance = Provenance.PROBABLE
        return Verdict(provenance, use.basis or "batch use")

    @staticmethod
    def lot_to_delivery(line: "DeliveryLineRow", delivery: "DeliveryRow") -> Verdict:
        flagged = delivery.state == DeliveryState.DUPLICATE_FLAGGED
        provenance = (
            Provenance.CONFLICTING if line.has_open_conflict or flagged else Provenance.CONFIRMED
        )
        return Verdict(provenance, f"invoice {delivery.invoice_ref}")

    @staticmethod
    def supplier_node() -> Verdict:
        return Verdict(Provenance.CONFIRMED, "delivery source")
