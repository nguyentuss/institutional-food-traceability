"""The one entry point of a trace. A view, a command, and a report call this service."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from kitchentrace.accounts.models import Organization
from kitchentrace.core.models import CrossOrgLink
from kitchentrace.lineage.builder import HEADCOUNT_DETAIL, LineageGraphBuilder
from kitchentrace.lineage.graph import LineageGraph, NodeKey, NodeKind


@dataclass(frozen=True)
class Exposure:
    batch_ids: tuple[int, ...]
    meal_ids: tuple[int, ...]
    session_ids: tuple[int, ...]
    headcount: int  # the sum of `headcount` over the sessions


@dataclass(frozen=True)
class TraceResult:
    graph: LineageGraph
    roots: tuple[NodeKey, ...]
    direction: Literal["forward", "backward"]

    @property
    def exposure(self) -> Exposure:
        def ids(kind: NodeKind) -> tuple[int, ...]:
            return tuple(sorted(int(node.key.id) for node in self.graph.nodes_of(kind)))

        headcount = sum(
            int(value)
            for node in self.graph.nodes_of(NodeKind.SESSION)
            for name, value in node.details
            if name == HEADCOUNT_DETAIL
        )
        return Exposure(
            batch_ids=ids(NodeKind.BATCH),
            meal_ids=ids(NodeKind.MEAL),
            session_ids=ids(NodeKind.SESSION),
            headcount=headcount,
        )


class TraceService:
    def __init__(self, org: Organization) -> None:
        self.org = org
        self.builder = LineageGraphBuilder(org)

    def _own(self, rows: Sequence) -> None:
        for row in rows:
            if row.org_id != self.org.pk:
                raise CrossOrgLink(f"{row._meta.label} {row.pk} belongs to another organization")

    def forward(self, lots: Sequence) -> TraceResult:
        self._own(lots)
        graph = self.builder.forward(lots)
        roots = tuple(NodeKey(NodeKind.LOT, str(pk)) for pk in sorted({lot.pk for lot in lots}))
        return TraceResult(graph, roots, "forward")

    def backward(self, *, sessions: Sequence = (), meals: Sequence = ()) -> TraceResult:
        self._own(sessions)
        self._own(meals)
        graph = self.builder.backward(sessions=sessions, meals=meals)
        roots = tuple(
            NodeKey(NodeKind.SESSION, str(pk)) for pk in sorted({s.pk for s in sessions})
        ) + tuple(NodeKey(NodeKind.MEAL, str(pk)) for pk in sorted({m.pk for m in meals}))
        return TraceResult(graph, roots, "backward")
