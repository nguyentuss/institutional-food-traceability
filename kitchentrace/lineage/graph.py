"""The lineage graph. Edges point from supply to consumption."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

from kitchentrace.core.enums import Provenance


class NodeKind(StrEnum):
    SUPPLIER = "supplier"
    DELIVERY = "delivery"
    LOT = "lot"
    BATCH = "batch"
    MEAL = "meal"
    SESSION = "session"
    GROUP = "group"
    GAP = "gap"


@dataclass(frozen=True)
class NodeKey:
    kind: NodeKind
    id: str  # the primary key as text. A gap uses "<kind of its parent>-<parent id>"

    def __str__(self) -> str:
        return f"{self.kind.value}:{self.id}"


@dataclass(frozen=True)
class Node:
    key: NodeKey
    label: str
    sub: str = ""
    provenance: Provenance = Provenance.CONFIRMED
    basis: str = ""
    details: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Edge:
    source: NodeKey
    target: NodeKey
    provenance: Provenance
    basis: str = ""


class LineageGraph:
    def __init__(self, nodes: Iterable[Node], edges: Iterable[Edge]):
        self._nodes: dict[NodeKey, Node] = {node.key: node for node in nodes}
        self._edges: tuple[Edge, ...] = tuple(edges)
        self._children: dict[NodeKey, list[Edge]] = defaultdict(list)
        self._parents: dict[NodeKey, list[Edge]] = defaultdict(list)
        for edge in self._edges:
            for end in (edge.source, edge.target):
                if end not in self._nodes:
                    raise ValueError(f"edge points to the unknown node {end}")
            self._children[edge.source].append(edge)
            self._parents[edge.target].append(edge)

    def __contains__(self, key: object) -> bool:
        return key in self._nodes

    @property
    def edges(self) -> tuple[Edge, ...]:
        return self._edges

    @property
    def nodes(self) -> list[Node]:
        return list(self._nodes.values())

    def node(self, key: NodeKey) -> Node:
        return self._nodes[key]

    def nodes_of(self, kind: NodeKind) -> list[Node]:
        return [node for node in self._nodes.values() if node.key.kind == kind]

    def children(self, key: NodeKey) -> list[Edge]:
        return list(self._children.get(key, ()))

    def parents(self, key: NodeKey) -> list[Edge]:
        return list(self._parents.get(key, ()))

    def gaps(self) -> list[Node]:
        return self.nodes_of(NodeKind.GAP)
