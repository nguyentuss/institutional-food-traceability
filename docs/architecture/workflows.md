# Workflows

The code holds each state machine as data, so a test and a diagram can read the same table.
The three diagrams on this page are written by `manage.py export_diagrams` and never by hand.
The workflow classes set a state and do not save it, and the service saves it with the audit entry.

## Incident states

An arrow label lists the guards of the step.
A guard returns the unmet requirements, and the page shows each one to the user in Vietnamese.
If any guard of a step has an unmet requirement, the step is blocked and the incident keeps its state.

--8<-- "docs/architecture/generated/incident-states.md"

| Guard | Rule |
| --- | --- |
| `CaseCountKnown` | The case count is greater than 0 |
| `CommonMealsKnown` | A common meal is chosen, or a note about common meals exists |
| `SampleStatusRecorded` | The state of the retained sample is recorded, also when no sample is left |
| `FalseAlarmReasonGiven` | The reason of the false alarm is written |
| `HasHold` | At least one hold exists |
| `CauseRecorded` | The cause is written |
| `CorrectiveActionsRecorded` | At least one corrective action is written |
| `LabEvidenceAttached` | An evidence item of the kind `LAB` exists |
| `HasEvidence` | At least one evidence item exists |
| `HasNotification` | At least one notification exists |

A notification to an external audience is blocked while the incident is in `REPORTED`.
The incident must move to `UNDER_INVESTIGATION` first.

## Hold states

A hold moves to `ASSIGNED` only with an assignee, and to `ESCALATED` only after its deadline.
The command `escalate_overdue_holds` moves each overdue hold in `PENDING` or `ASSIGNED` to `ESCALATED`.
The scheduler container runs it every five minutes, and a page view does not escalate anything.

--8<-- "docs/architecture/generated/hold-states.md"

## Provenance states

`ProvenanceMachine.ALLOWED` lists the legal changes.
A start arrow marks a new record.
`OUTDATED` is final, and a record in that state points to the record that replaced it.

Each target state needs fields, and the machine refuses the change without them.

| Target | Required fields |
| --- | --- |
| `CONFIRMED` | `author`, `event_time`, `entry_time`, `artifact_ref` |
| `PROBABLE` | `basis`, `corroborator` |
| `UNCERTAIN` | `note`, `accepted_by` |
| `MISSING` | `marker` |
| `CONFLICTING` | `value_a`, `value_b`, `resolution_state` |
| `OUTDATED` | `superseded_by` |

Each accepted change writes one `ProvenanceChange` row with the old state, the new state, the fields, and the actor.

--8<-- "docs/architecture/generated/provenance-states.md"
