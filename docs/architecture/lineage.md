# Lineage

The lineage package answers two questions.
Forward from a lot, which meals and sessions did it reach?
Backward from a session or a meal, which lots went into it?

## The graph model

Edges point from supply to consumption.
The chain is supplier, delivery, lot, batch, meal, session, and group.
A node has a `NodeKind` and a key such as `lot:12`.
An edge carries a provenance state and a short basis text.

A missing link does not disappear from the trace.
The builder adds a node of the kind `gap` with the parent in its key, and the page draws it with an explicit reason.
A reader sees what is unknown instead of a trace that looks complete.
The reason to keep the graph in memory and not in a graph database is in [ADR 0005](../adr/0005-provenance-states-and-gaps.md).

The trace is a pure computation over plain rows.
`LineageGraphBuilder` reads the rows with a fixed number of queries.
`assemble_forward` and `assemble_backward` then build the graph with no query, so tests can run them on small data.

## The rule table

`ProvenanceRules` is the one place that sets the provenance of a node or an edge.

| Link | Result |
| --- | --- |
| Lot with a supplier code | `CONFIRMED` |
| Lot with a proxy code | `MISSING` |
| Lot to batch | The state stored on `BatchLotUse` |
| Batch to meal | `PROBABLE` if the batch was entered late, else `CONFIRMED` |
| Meal to session | `UNCERTAIN` if the headcount does not match the roster, else `CONFIRMED` |
| Session to group | `MISSING` with no roster reference, else the state of the session link |
| Lot to delivery | `CONFLICTING` for an open conflict or a flagged duplicate, else `CONFIRMED` |

In a backward trace, a confirmed lot use is lowered to the state of the lot, and then to `PROBABLE` for a late batch.
A change of a stored provenance goes through `ProvenanceMachine.change`, which is in [Workflows](workflows.md).

## One trace request

The view reads the permission from `POLICY`, loads the root object for the organization, and asks `TraceService`.
The service refuses a root that belongs to another organization.

```mermaid
sequenceDiagram
    actor user as User
    participant view as Trace view
    participant policy as POLICY
    participant service as TraceService
    participant builder as LineageGraphBuilder
    participant db as Database
    participant rules as ProvenanceRules
    user->>view: GET trace page
    view->>policy: allows(role, trace.view)
    policy-->>view: yes
    view->>db: load the root with for_org(org)
    view->>service: forward or backward
    service->>builder: build the graph
    builder->>db: read the rows
    db-->>builder: plain rows
    builder->>rules: provenance of each node and edge
    rules-->>builder: state and basis
    builder-->>service: LineageGraph
    service-->>view: TraceResult with the exposure
    view-->>user: hop table and explorer drawing
```

The exposure is the set of batches, meals, and sessions that the trace reaches, with the sum of the headcounts.
The presenters turn the graph into a table of hops and into a tree layout for the explorer drawing.
