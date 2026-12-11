# Requirements (FR-001\u2026)
FR-001 Receiving: 5-line delivery incl. no-lot proxy + rejection <3min.
FR-002 Duplicate detection: same supplier+date+lines \u2192 warning + merge offer, never overwrite.
FR-003 Conflicts: both qty values preserved + resolution state.
FR-004 Batch: 3 lots <1min; today's lots preselected; late back-fill \u2192 entered_late, PROBABLE max.
FR-005 Session: bind 2 meals + headcount; roster mismatch flagged.
FR-006 Sample: nullable batch/session = UNLINKED exception, not silence.
FR-007 Forward trace lot\u2192groups; backward session/meal\u2192suppliers; Missing = gap nodes.
FR-008 Provenance machine: 6 states, field requirements, illegal-transition rejection, audit each.
FR-009 Incident guards: REPORTED\u2192UNDER_INVESTIGATION (cases+meals+samples) \u2192CONTAINED (holds) \u2192RESOLVED (lab+cause+correctives) \u2192DOCUMENTED (checklist); FALSE_ALARM terminal w/ reason.
FR-010 External notify from REPORTED rejected (cucumber guard).
FR-011 Hold CONFIRMED only on photo/ack; overdue \u2192 ESCALATED (cron/command + on-view).
FR-012 Notifications: template per audience\u00d7state, send log, SIMULATED external only.
FR-013 Evidence: lab docs attached never interpreted; append-only audit; supersede chains \u2192 OUTDATED.
FR-014 Dossier: Summary/Scope/Trace/Unresolved/Evidence/Actions/Notifications/Timeline/Resolution; MISSING explicit; byte-reproducible; CSV edges.
FR-015 Auth: AUTHORITY_READONLY zero POST; org isolation; kitchen sees no admin links.
Stories: research \u00a712 (19); UCs \u00a713 UC1\u2013UC9.
