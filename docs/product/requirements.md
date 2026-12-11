# Requirements

Each requirement has one acceptance rule.
The research source is in `docs/research/domain-research.md`, section 12 for the stories and section 13 for the use cases.

| Id | Requirement | Acceptance rule |
| --- | --- | --- |
| FR-001 | The user can log a receiving, including a line with no lot code and a rejection | A delivery of five lines, with one proxy lot and one rejection, is saved in under three minutes |
| FR-002 | The system detects a duplicate delivery | If the supplier, the date, and the lines are the same, the system shows a warning and offers a merge. It never overwrites |
| FR-003 | The system keeps both values of a conflict | Both quantities are stored with a resolution state |
| FR-004 | The user can log a batch with its lots | A batch with three lots is saved in under one minute, and today's lots are preselected. A late back-fill is marked as entered late and is at most `PROBABLE` |
| FR-005 | The user can bind meals and a headcount to a session | A session with two meals and a headcount is saved, and a roster mismatch is flagged |
| FR-006 | The system shows a sample that has no batch or no session | The sample appears as an `UNLINKED` exception and not as silence |
| FR-007 | The user can run a forward and a backward trace | The forward trace goes from a lot to the groups. The backward trace goes from a session or a meal to the suppliers. A missing link shows as a gap node |
| FR-008 | The system keeps six provenance states | An illegal transition is rejected, each field requirement is enforced, and each transition writes an audit entry |
| FR-009 | The system guards each incident transition | `REPORTED` to `UNDER_INVESTIGATION` needs cases, meals, and samples. `CONTAINED` needs holds. `RESOLVED` needs a lab result, a cause, and corrective actions. `DOCUMENTED` needs the checklist. `FALSE_ALARM` is final and needs a reason |
| FR-010 | The system rejects an external notification from `REPORTED` | A send to an external audience from `REPORTED` returns an error |
| FR-011 | A hold reaches `CONFIRMED` only with a photo or an acknowledgement | An overdue hold moves to `ESCALATED` by a command and when a user opens the page |
| FR-012 | The system sends notifications from templates | Each audience and state has a template and a send log. Only `SIMULATED` external sends exist |
| FR-013 | The system keeps evidence | A lab document is attached and never interpreted. The audit log is append only. A superseded record becomes `OUTDATED` |
| FR-014 | The system compiles a dossier | It has the sections Summary, Scope, Trace, Unresolved, Evidence, Actions, Notifications, Timeline, and Resolution. Each gap shows as `MISSING`. Two builds give the same bytes. A CSV of the edges exists |
| FR-015 | The system enforces access | `AUTHORITY_READONLY` can send no POST request. A user sees only the data of the own organization. A kitchen user sees no admin link |
