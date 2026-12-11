"""Place the nodes of a trace on a canvas: one column for each kind, one node drawn one time."""

from itertools import pairwise
from typing import Any

from kitchentrace.core.enums import Provenance
from kitchentrace.lineage.graph import Edge, NodeKey, NodeKind
from kitchentrace.lineage.service import TraceResult

COL_W = 200
ROW_H = 64
TOP = 30
LEFT = 24

TRACE_ORDER = {
    "forward": (NodeKind.LOT, NodeKind.BATCH, NodeKind.MEAL, NodeKind.SESSION, NodeKind.GROUP),
    "backward": (
        NodeKind.SESSION,
        NodeKind.MEAL,
        NodeKind.BATCH,
        NodeKind.LOT,
        NodeKind.DELIVERY,
        NodeKind.SUPPLIER,
    ),
}


class TreeLayout:
    def __init__(self, result: TraceResult):
        self.result = result

    def compute(self) -> dict[str, Any]:
        """Keys: nodes, edges, width, height, root."""
        graph = self.result.graph
        forward = self.result.direction == "forward"
        roots = [root for root in self.result.roots if root in graph]
        if not roots:
            return {"nodes": [], "edges": [], "width": 600, "height": 120, "root": ""}

        def walk_edges(key: NodeKey) -> list[Edge]:
            return graph.children(key) if forward else graph.parents(key)

        def far_end(edge: Edge) -> NodeKey:
            return edge.target if forward else edge.source

        present = {node.key.kind for node in graph.nodes}
        columns = {
            kind: index
            for index, kind in enumerate(
                k for k in TRACE_ORDER[self.result.direction] if k in present
            )
        }

        order: list[NodeKey] = []
        incoming: dict[NodeKey, list] = {}
        walk_parent: dict[NodeKey, NodeKey] = {}
        seen: set[NodeKey] = set()

        def visit(key: NodeKey) -> None:
            if key in seen:
                return
            seen.add(key)
            order.append(key)
            for edge in walk_edges(key):
                child = far_end(edge)
                incoming.setdefault(child, []).append(edge)
                walk_parent.setdefault(child, key)
                visit(child)

        for root in roots:
            visit(root)

        column: dict[NodeKey, int] = {}
        for key in order:
            if key.kind == NodeKind.GAP:
                column[key] = column[walk_parent[key]] + 1 if key in walk_parent else 0
            else:
                column[key] = columns[key.kind]

        y: dict[NodeKey, float] = {}
        cursor = [TOP]

        def place(key: NodeKey) -> float:
            if key in y:
                return y[key]
            kids = [far_end(edge) for edge in walk_edges(key)]
            if not kids:
                y[key] = cursor[0]
                cursor[0] += ROW_H
            else:
                ys = [place(kid) for kid in kids]
                y[key] = round(sum(ys) / len(ys))
            return y[key]

        for root in roots:
            place(root)

        by_column: dict[int, list[NodeKey]] = {}
        for key in order:
            by_column.setdefault(column[key], []).append(key)
        for keys in by_column.values():
            keys.sort(key=lambda k: y[k])
            for before, after in pairwise(keys):
                if y[after] - y[before] < ROW_H:
                    y[after] = y[before] + ROW_H

        nodes = []
        for key in order:
            node = graph.node(key)
            if key in incoming:
                weakest = Provenance.weakest(*(e.provenance for e in incoming[key]))
                edge = next(e for e in incoming[key] if e.provenance == weakest)
                provenance, basis = weakest, edge.basis
            else:
                provenance, basis = node.provenance, node.basis
            nodes.append(
                {
                    "key": str(key),
                    "type": key.kind.value,
                    "label": node.label,
                    "sub": node.sub,
                    "provenance": provenance.value,
                    "basis": basis,
                    "detail": dict(node.details),
                    "x": LEFT + column[key] * COL_W,
                    "y": y[key],
                    "depth": column[key],
                }
            )

        edges = []
        for key in order:
            for edge in walk_edges(key):
                child = far_end(edge)
                x1 = LEFT + column[key] * COL_W + 168
                x2 = LEFT + column[child] * COL_W - 10
                edges.append(
                    {
                        "fx": LEFT + column[key] * COL_W,
                        "fy": y[key],
                        "tx": LEFT + column[child] * COL_W,
                        "ty": y[child],
                        "prov": edge.provenance.value,
                        "fkey": str(key),
                        "tkey": str(child),
                        "mx": (x1 + x2) // 2,
                        "my": (y[key] + y[child]) // 2,
                    }
                )
        max_column = max(column.values())
        return {
            "nodes": nodes,
            "edges": edges,
            "width": LEFT * 2 + max_column * COL_W + 190,
            "height": max(max(y.values()) + ROW_H // 2, TOP * 2) + 10,
            "root": str(roots[0]),
        }
