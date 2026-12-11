# Architecture
## Decision: Django 5 + SQLite WAL + templates + HTMX
Reason: batteries-included auth/migrations/admin; zero-ops reproducible DB; no JS build for kitchen speed.
Alternative: FastAPI+React+Postgres. Trade-off: more assembly, heavier ops; rejected for small team.
## Decision: ORM + migrations (no graph DB)
Reason: lineage = linked records + traversal queries; graph DB unjustified (K9).
Alternative: Neo4j. Trade-off: ops + impedance; rejected.
## Decision: OrgQuerySet mixin + central permissions matrix
Reason: single tenant filter + single role table avoids scattered decorators.
Alternative: per-view checks / django-guardian. Trade-off: inconsistency / overkill.
## Decision: Pure-Python trace engine, gap nodes
Reason: tiny graph; Missing links must render not drop.
Alternative: recursive SQL. Trade-off: less explicit provenance.
## Decision: State machines in code (provenance.py, transitions.py)
Reason: guards + tests beat DB constraints for evidence preconditions.
## Decision: Cron/command + on-view escalation (no broker)
Reason: overdue check cheap; broker unjustified.
## Decision: Local MEDIA_ROOT files
Reason: photos/lab PDFs small pilot. Alternative: S3; later swap.
