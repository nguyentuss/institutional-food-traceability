# Domain Model
Org → Supplier(canonical+aliases verbatim) → Product → Lot(external nullable, proxy nullable) → Delivery(lines, reject w/ reason+photo) → PreparationBatch ↔ BatchLotUse(lot, qty?, provenance) → Meal ↔ MealBatch (holdover: 1 batch→N sessions) → ServingSession(location,date,slot,roster_ref,headcount) ↔ SessionMeal → RetainedSample(meal, batch?, session?) → Incident(state) → HoldAction(scope,assignee,deadline,state,evidence) + Notification(audience,gate,log) + EvidenceItem(kind,link,verification) + AuditEntry(append-only).
Invariants:
- NULL external_code legal → renders Missing/proxy.
- Nullable sample links = UNLINKED exception.
- Late batch → PROBABLE cap.
- Headcount vs roster >max(5,5%) → mismatch.
- CONFLICTING preserves both values.
- Corrections → supersede chain, never overwrite.
- Holds overdue + unconfirmed → ESCALATED.
