# Domain Model
Org \u2192 Supplier(canonical+aliases verbatim) \u2192 Product \u2192 Lot(external nullable, proxy nullable) \u2192 Delivery(lines, reject w/ reason+photo) \u2192 PreparationBatch \u2194 BatchLotUse(lot, qty?, provenance) \u2192 Meal \u2194 MealBatch (holdover: 1 batch\u2192N sessions) \u2192 ServingSession(location,date,slot,roster_ref,headcount) \u2194 SessionMeal \u2192 RetainedSample(meal, batch?, session?) \u2192 Incident(state) \u2192 HoldAction(scope,assignee,deadline,state,evidence) + Notification(audience,gate,log) + EvidenceItem(kind,link,verification) + AuditEntry(append-only).
Invariants:
- NULL external_code legal \u2192 renders Missing/proxy.
- Nullable sample links = UNLINKED exception.
- Late batch \u2192 PROBABLE cap.
- Headcount vs roster >max(5,5%) \u2192 mismatch.
- CONFLICTING preserves both values.
- Corrections \u2192 supersede chain, never overwrite.
- Holds overdue + unconfirmed \u2192 ESCALATED.
