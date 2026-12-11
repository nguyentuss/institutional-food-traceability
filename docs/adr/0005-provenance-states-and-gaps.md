# ADR 0005: Six provenance states, and a gap node for each missing link

Status: Accepted

## Context

After a food safety event the team must know which parts of a trace are solid and which are not.
A trace that hides a missing record looks complete and leads to a wrong decision.

## Decision

Each fact and each link has one of six states: `CONFIRMED`, `PROBABLE`, `UNCERTAIN`, `MISSING`, `CONFLICTING`, and `OUTDATED`.
`ProvenanceMachine` lists the legal changes and the fields that each state needs.
`ProvenanceRules` is the one place that sets the state of a node or an edge in a trace.
The graph builder adds a gap node for each missing link, and the page draws it with a reason.

## Consequences

- A reader sees what is unknown, and a conflict keeps both values.
- A correction creates a new row and does not overwrite the old one.
- The graph is built in plain Python over rows. This keeps the explicit provenance and is easy to test. A recursive SQL query was the alternative, and it shows less about the reason for a link.
- Each state change needs fields, so the user fills in more when the state is strong.
