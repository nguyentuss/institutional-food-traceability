"""Load the rows of a trace with a fixed number of queries, and assemble the graph from them."""

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import TYPE_CHECKING, Any

from kitchentrace.accounts.models import Organization
from kitchentrace.core.enums import Provenance
from kitchentrace.lineage.graph import Edge, LineageGraph, Node, NodeKey, NodeKind
from kitchentrace.lineage.rules import ProvenanceRules as Rules
from kitchentrace.lineage.rules import Verdict

if TYPE_CHECKING:
    from kitchentrace.operations.models import (
        BatchLotUse,
        DeliveryLine,
        Lot,
        Meal,
        PreparationBatch,
        ServingSession,
    )

HEADCOUNT_DETAIL = "Suất"


@dataclass(frozen=True)
class LotRow:
    id: int
    code: str
    has_supplier_code: bool
    product: str
    supplier_name: str = ""


@dataclass(frozen=True)
class LotUseRow:
    lot_id: int
    batch_id: int
    provenance: str = Provenance.CONFIRMED
    basis: str = ""


@dataclass(frozen=True)
class BatchRow:
    id: int
    dish: str
    kitchen: str
    started_at: datetime
    entered_late: bool = False


@dataclass(frozen=True)
class MealBatchRow:
    meal_id: int
    batch_id: int


@dataclass(frozen=True)
class MealRow:
    id: int
    name: str
    date: date


@dataclass(frozen=True)
class SessionMealRow:
    session_id: int
    meal_id: int


@dataclass(frozen=True)
class SessionRow:
    id: int
    location: str
    date: date
    slot: str
    headcount: int
    roster_ref: str = ""
    headcount_mismatch: bool = False


@dataclass(frozen=True)
class DeliveryRow:
    id: int
    invoice_ref: str
    received_at: datetime
    state: str
    supplier_id: int
    supplier_name: str


@dataclass(frozen=True)
class DeliveryLineRow:
    id: int
    lot_id: int | None
    delivery: DeliveryRow
    has_open_conflict: bool = False


@dataclass(frozen=True)
class LineageRows:
    """Plain rows from the database. The assemble step uses no query."""

    lots: tuple[LotRow, ...] = ()
    lot_uses: tuple[LotUseRow, ...] = ()
    batches: tuple[BatchRow, ...] = ()
    meal_batches: tuple[MealBatchRow, ...] = ()
    meals: tuple[MealRow, ...] = ()
    session_meals: tuple[SessionMealRow, ...] = ()
    sessions: tuple[SessionRow, ...] = ()
    delivery_lines: tuple[DeliveryLineRow, ...] = ()


def _key(kind: NodeKind, ident: object) -> NodeKey:
    return NodeKey(kind, str(ident))


def _gap_key(parent: NodeKey) -> NodeKey:
    return NodeKey(NodeKind.GAP, f"{parent.kind.value}-{parent.id}")


class _Collector:
    """Collects nodes and edges. A second edge between two nodes keeps the weakest provenance."""

    def __init__(self) -> None:
        self.nodes: dict[NodeKey, Node] = {}
        self.edges: dict[tuple[NodeKey, NodeKey], Edge] = {}

    def add_node(self, node: Node) -> NodeKey:
        self.nodes.setdefault(node.key, node)
        return node.key

    def link(self, source: NodeKey, target: NodeKey, verdict: Verdict) -> None:
        pair = (source, target)
        old = self.edges.get(pair)
        if old is not None:
            weakest = Provenance.weakest(old.provenance, verdict.provenance)
            if weakest == old.provenance:
                return
        self.edges[pair] = Edge(source, target, verdict.provenance, verdict.basis)

    def gap(self, parent: NodeKey, label: str, basis: str, hint: str) -> NodeKey:
        key = _gap_key(parent)
        self.add_node(
            Node(
                key,
                label,
                provenance=Provenance.MISSING,
                basis=basis,
                details=(("Gợi ý", hint),),
            )
        )
        return key

    def graph(self) -> LineageGraph:
        return LineageGraph(self.nodes.values(), self.edges.values())


def _lot_node(lot: LotRow) -> Node:
    verdict = Rules.lot_node(lot)
    return Node(
        _key(NodeKind.LOT, lot.id),
        lot.code,
        sub=lot.product,
        provenance=verdict.provenance,
        basis=verdict.basis,
        details=(
            ("Sản phẩm", lot.product),
            ("Nhà cung cấp", lot.supplier_name or "chưa rõ"),
        ),
    )


def _batch_node(batch: BatchRow) -> Node:
    return Node(
        _key(NodeKind.BATCH, batch.id),
        batch.dish,
        sub=batch.started_at.strftime("%d/%m %H:%M"),
        details=(
            ("Bếp", batch.kitchen),
            ("Bắt đầu", batch.started_at.strftime("%d/%m/%Y %H:%M")),
            ("Ghi trễ", "có" if batch.entered_late else "không"),
        ),
    )


def _meal_node(meal: MealRow) -> Node:
    return Node(
        _key(NodeKind.MEAL, meal.id),
        meal.name,
        sub=str(meal.date),
        details=(("Ngày", str(meal.date)),),
    )


def _session_node(session: SessionRow) -> Node:
    verdict = Rules.meal_to_session(session)
    return Node(
        _key(NodeKind.SESSION, session.id),
        f"{session.location} · {session.slot}",
        sub=f"{session.date} · {session.headcount} suất",
        provenance=verdict.provenance,
        basis="lệch danh sách" if session.headcount_mismatch else "phục vụ",
        details=(
            ("Điểm", session.location),
            ("Ngày", str(session.date)),
            ("Ca", session.slot),
            (HEADCOUNT_DETAIL, str(session.headcount)),
            ("Danh sách", session.roster_ref or "—"),
        ),
    )


def _group_node(session: SessionRow) -> Node:
    verdict = Rules.session_to_group(session)
    return Node(
        _key(NodeKind.GROUP, session.id),
        session.roster_ref or f"{session.headcount} người",
        sub="nhóm ăn",
        provenance=verdict.provenance,
        basis=verdict.basis,
        details=(("Quy mô", str(session.headcount)),),
    )


def _delivery_node(delivery: DeliveryRow) -> Node:
    return Node(
        _key(NodeKind.DELIVERY, delivery.id),
        delivery.invoice_ref or f"Phiếu {delivery.id}",
        sub=delivery.received_at.strftime("%d/%m %H:%M"),
        details=(("NCC", delivery.supplier_name),),
    )


def _supplier_node(delivery: DeliveryRow) -> Node:
    return Node(_key(NodeKind.SUPPLIER, delivery.supplier_id), delivery.supplier_name, sub="nguồn")


class _Index:
    """Rows grouped by the id that a walk starts from. A link to a missing row is dropped."""

    def __init__(self, rows: LineageRows):
        self.lots = {row.id: row for row in rows.lots}
        self.batches = {row.id: row for row in rows.batches}
        self.meals = {row.id: row for row in rows.meals}
        self.sessions = {row.id: row for row in rows.sessions}
        self.uses_by_lot = self._group(rows.lot_uses, "lot_id")
        self.uses_by_batch = self._group(rows.lot_uses, "batch_id")
        self.meal_batches_by_batch = self._group(rows.meal_batches, "batch_id")
        self.meal_batches_by_meal = self._group(rows.meal_batches, "meal_id")
        self.session_meals_by_meal = self._group(rows.session_meals, "meal_id")
        self.session_meals_by_session = self._group(rows.session_meals, "session_id")
        self.lines_by_lot = self._group(rows.delivery_lines, "lot_id")

    @staticmethod
    def _group(rows: Iterable[Any], attribute: str) -> defaultdict[int, list[Any]]:
        grouped: defaultdict[int, list[Any]] = defaultdict(list)
        for row in rows:
            grouped[getattr(row, attribute)].append(row)
        return grouped


def assemble_forward(rows: LineageRows, roots: Sequence[int]) -> LineageGraph:
    index = _Index(rows)
    out = _Collector()
    expanded: set[NodeKey] = set()

    def expand_meal(meal: MealRow) -> None:
        meal_key = _key(NodeKind.MEAL, meal.id)
        if meal_key in expanded:
            return
        expanded.add(meal_key)
        sessions = [
            index.sessions[sm.session_id]
            for sm in index.session_meals_by_meal[meal.id]
            if sm.session_id in index.sessions
        ]
        if not sessions:
            gap = out.gap(
                meal_key, f"meal {meal.name} has no session", "meal in no session", "tạo buổi ăn"
            )
            out.link(meal_key, gap, Verdict(Provenance.MISSING, "meal in no session"))
        for session in sessions:
            session_key = out.add_node(_session_node(session))
            out.link(meal_key, session_key, Rules.meal_to_session(session))
            group_key = out.add_node(_group_node(session))
            out.link(session_key, group_key, Rules.session_to_group(session))

    def expand_batch(batch: BatchRow) -> None:
        batch_key = _key(NodeKind.BATCH, batch.id)
        if batch_key in expanded:
            return
        expanded.add(batch_key)
        meals = [
            index.meals[mb.meal_id]
            for mb in index.meal_batches_by_batch[batch.id]
            if mb.meal_id in index.meals
        ]
        if not meals:
            gap = out.gap(
                batch_key,
                f"batch {batch.dish} is in no meal",
                "batch in no meal",
                "gắn mẻ vào món ăn",
            )
            out.link(batch_key, gap, Verdict(Provenance.MISSING, "batch in no meal"))
        for meal in meals:
            meal_key = out.add_node(_meal_node(meal))
            out.link(batch_key, meal_key, Rules.batch_to_meal(batch))
            expand_meal(meal)

    for lot_id in roots:
        lot = index.lots.get(lot_id)
        if lot is None:
            continue
        lot_key = out.add_node(_lot_node(lot))
        for use in index.uses_by_lot[lot.id]:
            batch = index.batches.get(use.batch_id)
            if batch is None:
                continue
            batch_key = out.add_node(_batch_node(batch))
            out.link(lot_key, batch_key, Rules.lot_to_batch(use, lot))
            expand_batch(batch)
    return out.graph()


def assemble_backward(
    rows: LineageRows, *, sessions: Sequence[int] = (), meals: Sequence[int] = ()
) -> LineageGraph:
    index = _Index(rows)
    out = _Collector()
    expanded: set[NodeKey] = set()

    def expand_lot(lot: LotRow) -> None:
        lot_key = _key(NodeKind.LOT, lot.id)
        if lot_key in expanded:
            return
        expanded.add(lot_key)
        lines = index.lines_by_lot[lot.id]
        if not lines:
            gap = out.gap(
                lot_key,
                f"lot {lot.code} has no delivery",
                "no delivery line",
                "kiểm tra phiếu nhận",
            )
            out.link(gap, lot_key, Verdict(Provenance.MISSING, "no delivery line"))
        for line in lines:
            delivery = line.delivery
            delivery_key = out.add_node(_delivery_node(delivery))
            out.link(delivery_key, lot_key, Rules.lot_to_delivery(line, delivery))
            supplier_key = out.add_node(_supplier_node(delivery))
            out.link(supplier_key, delivery_key, Rules.supplier_node())

    def expand_batch(batch: BatchRow) -> None:
        batch_key = _key(NodeKind.BATCH, batch.id)
        if batch_key in expanded:
            return
        expanded.add(batch_key)
        uses = [use for use in index.uses_by_batch[batch.id] if use.lot_id in index.lots]
        if not uses:
            gap = out.gap(
                batch_key,
                f"batch {batch.dish} has no lots",
                "missing transfer/use",
                "ghi lô đã dùng cho mẻ",
            )
            out.link(gap, batch_key, Verdict(Provenance.MISSING, "missing transfer/use"))
        for use in uses:
            lot = index.lots[use.lot_id]
            lot_key = out.add_node(_lot_node(lot))
            out.link(lot_key, batch_key, Rules.lot_backward(use, lot, batch))
            expand_lot(lot)

    def expand_meal(meal: MealRow) -> None:
        meal_key = _key(NodeKind.MEAL, meal.id)
        if meal_key in expanded:
            return
        expanded.add(meal_key)
        batches = [
            index.batches[mb.batch_id]
            for mb in index.meal_batches_by_meal[meal.id]
            if mb.batch_id in index.batches
        ]
        if not batches:
            gap = out.gap(
                meal_key,
                f"meal {meal.name} has no batches",
                "unlinked meal",
                "ghi bù mẻ (PROBABLE)",
            )
            out.link(gap, meal_key, Verdict(Provenance.MISSING, "unlinked meal"))
        for batch in batches:
            batch_key = out.add_node(_batch_node(batch))
            out.link(batch_key, meal_key, Rules.batch_to_meal(batch))
            expand_batch(batch)

    for session_id in sessions:
        session = index.sessions.get(session_id)
        if session is None:
            continue
        session_key = out.add_node(_session_node(session))
        linked = [
            index.meals[sm.meal_id]
            for sm in index.session_meals_by_session[session.id]
            if sm.meal_id in index.meals
        ]
        if not linked:
            gap = out.gap(session_key, "no meals bound", "session has no meals", "gắn món vào buổi")
            out.link(gap, session_key, Verdict(Provenance.MISSING, "session has no meals"))
        for meal in linked:
            meal_key = out.add_node(_meal_node(meal))
            out.link(meal_key, session_key, Verdict(Provenance.CONFIRMED, "in session"))
            expand_meal(meal)
    for meal_id in meals:
        found = index.meals.get(meal_id)
        if found is None:
            continue
        out.add_node(_meal_node(found))
        expand_meal(found)
    return out.graph()


class LineageGraphBuilder:
    def __init__(self, org: Organization) -> None:
        self.org = org

    def forward(self, lots: Sequence) -> LineageGraph:
        """Four queries: the lots, their uses, the meals of the batches, and the sessions."""
        from kitchentrace.operations.models import BatchLotUse, Lot, MealBatch, SessionMeal

        ids = sorted({lot.pk for lot in lots})
        if not ids:
            return LineageGraph([], [])
        lot_rows = tuple(
            _lot_row(lot)
            for lot in Lot.objects.for_org(self.org)
            .filter(pk__in=ids)
            .select_related("product", "supplier")
            .order_by("pk")
        )
        uses = list(
            BatchLotUse.objects.for_org(self.org)
            .filter(lot_id__in=ids)
            .select_related("batch")
            .order_by("pk")
        )
        batch_ids = {use.batch_id for use in uses}
        meal_batches = list(
            MealBatch.objects.for_org(self.org)
            .filter(batch_id__in=batch_ids)
            .select_related("meal")
            .order_by("pk")
        )
        meal_ids = {mb.meal_id for mb in meal_batches}
        session_meals = list(
            SessionMeal.objects.for_org(self.org)
            .filter(meal_id__in=meal_ids)
            .select_related("session", "session__location")
            .order_by("pk")
        )
        rows = LineageRows(
            lots=lot_rows,
            lot_uses=tuple(_use_row(use) for use in uses),
            batches=_unique(_batch_row(use.batch) for use in uses),
            meal_batches=tuple(MealBatchRow(mb.meal_id, mb.batch_id) for mb in meal_batches),
            meals=_unique(_meal_row(mb.meal) for mb in meal_batches),
            session_meals=tuple(SessionMealRow(sm.session_id, sm.meal_id) for sm in session_meals),
            sessions=_unique(_session_row(sm.session) for sm in session_meals),
        )
        return assemble_forward(rows, ids)

    def backward(self, *, sessions: Sequence = (), meals: Sequence = ()) -> LineageGraph:
        """Five queries: the roots, the meals, the batches, the lots, and the delivery lines."""
        from kitchentrace.operations.models import (
            BatchLotUse,
            DeliveryLine,
            Meal,
            MealBatch,
            ServingSession,
            SessionMeal,
        )

        session_ids = sorted({session.pk for session in sessions})
        root_meal_ids = sorted({meal.pk for meal in meals})
        if not session_ids and not root_meal_ids:
            return LineageGraph([], [])
        session_rows: tuple[SessionRow, ...] = ()
        session_meals: list = []
        meal_rows: list[MealRow] = []
        if session_ids:
            session_rows = tuple(
                _session_row(session)
                for session in ServingSession.objects.for_org(self.org)
                .filter(pk__in=session_ids)
                .select_related("location")
                .order_by("pk")
            )
            session_meals = list(
                SessionMeal.objects.for_org(self.org)
                .filter(session_id__in=session_ids)
                .select_related("meal")
                .order_by("pk")
            )
            meal_rows.extend(_meal_row(sm.meal) for sm in session_meals)
        if root_meal_ids:
            meal_rows.extend(
                _meal_row(meal)
                for meal in Meal.objects.for_org(self.org)
                .filter(pk__in=root_meal_ids)
                .order_by("pk")
            )
        all_meals = _unique(meal_rows)
        meal_batches = list(
            MealBatch.objects.for_org(self.org)
            .filter(meal_id__in=[meal.id for meal in all_meals])
            .select_related("batch")
            .order_by("pk")
        )
        batch_ids = {mb.batch_id for mb in meal_batches}
        uses = list(
            BatchLotUse.objects.for_org(self.org)
            .filter(batch_id__in=batch_ids)
            .select_related("lot", "lot__product", "lot__supplier")
            .order_by("pk")
        )
        lot_ids = {use.lot_id for use in uses}
        lines = list(
            DeliveryLine.objects.for_org(self.org)
            .filter(lot_id__in=lot_ids)
            .select_related("delivery", "delivery__supplier")
            .order_by("pk")
        )
        rows = LineageRows(
            lots=_unique(_lot_row(use.lot) for use in uses),
            lot_uses=tuple(_use_row(use) for use in uses),
            batches=_unique(_batch_row(mb.batch) for mb in meal_batches),
            meal_batches=tuple(MealBatchRow(mb.meal_id, mb.batch_id) for mb in meal_batches),
            meals=all_meals,
            session_meals=tuple(SessionMealRow(sm.session_id, sm.meal_id) for sm in session_meals),
            sessions=session_rows,
            delivery_lines=tuple(_line_row(line) for line in lines),
        )
        return assemble_backward(rows, sessions=session_ids, meals=root_meal_ids)


def _unique(rows: Iterable[Any]) -> tuple[Any, ...]:
    return tuple({row.id: row for row in rows}.values())


def _lot_row(lot: "Lot") -> LotRow:
    return LotRow(
        id=lot.pk,
        code=lot.code or "",
        has_supplier_code=lot.has_supplier_code,
        product=str(lot.product),
        supplier_name=str(lot.supplier) if lot.supplier else "",
    )


def _use_row(use: "BatchLotUse") -> LotUseRow:
    return LotUseRow(
        lot_id=use.lot_id, batch_id=use.batch_id, provenance=use.provenance, basis=use.basis
    )


def _batch_row(batch: "PreparationBatch") -> BatchRow:
    return BatchRow(
        id=batch.pk,
        dish=batch.dish,
        kitchen=batch.kitchen,
        started_at=batch.started_at,
        entered_late=batch.entered_late,
    )


def _meal_row(meal: "Meal") -> MealRow:
    return MealRow(id=meal.pk, name=meal.name, date=meal.date)


def _session_row(session: "ServingSession") -> SessionRow:
    return SessionRow(
        id=session.pk,
        location=session.location.name,
        date=session.date,
        slot=session.slot,
        headcount=session.headcount,
        roster_ref=session.roster_ref,
        headcount_mismatch=session.headcount_mismatch,
    )


def _line_row(line: "DeliveryLine") -> DeliveryLineRow:
    delivery = line.delivery
    return DeliveryLineRow(
        id=line.pk,
        lot_id=line.lot_id,
        has_open_conflict=line.has_open_conflict,
        delivery=DeliveryRow(
            id=delivery.pk,
            invoice_ref=delivery.invoice_ref,
            received_at=delivery.received_at,
            state=delivery.state,
            supplier_id=delivery.supplier_id,
            supplier_name=delivery.supplier.canonical_name,
        ),
    )
