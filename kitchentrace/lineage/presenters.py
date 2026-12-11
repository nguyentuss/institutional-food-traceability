"""Flat views of a trace result: the hop table of a page, a report, and a CSV file."""

import csv
from dataclasses import dataclass
from typing import Protocol

from kitchentrace.core.enums import Provenance
from kitchentrace.lineage.graph import NodeKey, NodeKind
from kitchentrace.lineage.provenance import GAP_STATES
from kitchentrace.lineage.service import TraceResult


@dataclass(frozen=True)
class HopRow:
    kind: NodeKind
    id: str
    label: str
    provenance: Provenance
    basis: str
    depth: int


class CsvStream(Protocol):
    """A file, a buffer, or an HTTP response."""

    def write(self, text: str, /) -> object: ...


def write_hop_csv(rows: list[HopRow], stream: CsvStream) -> None:
    writer = csv.writer(stream)
    writer.writerow(["hop_type", "id", "label", "provenance", "basis"])
    for row in rows:
        writer.writerow([row.kind.value, row.id, row.label, row.provenance.value, row.basis])


class HopTable:
    def __init__(self, result: TraceResult):
        self.result = result

    def rows(self) -> list[HopRow]:
        """Depth-first from each root. One row for each root and for each edge."""
        graph = self.result.graph
        forward = self.result.direction == "forward"
        out: list[HopRow] = []

        def walk(key: NodeKey, depth: int) -> None:
            edges = graph.children(key) if forward else graph.parents(key)
            for edge in edges:
                other = edge.target if forward else edge.source
                node = graph.node(other)
                out.append(
                    HopRow(
                        node.key.kind,
                        node.key.id,
                        node.label,
                        edge.provenance,
                        edge.basis,
                        depth,
                    )
                )
                walk(other, depth + 1)

        for root in self.result.roots:
            if root not in graph:
                continue
            node = graph.node(root)
            out.append(HopRow(root.kind, root.id, node.label, node.provenance, node.basis, 0))
            walk(root, 1)
        return out

    def unresolved(self) -> list[HopRow]:
        return [row for row in self.rows() if row.provenance in GAP_STATES]

    def write_csv(self, stream: CsvStream) -> None:
        write_hop_csv(self.rows(), stream)
