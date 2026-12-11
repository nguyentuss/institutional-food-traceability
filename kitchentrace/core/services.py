from kitchentrace.evidence.audit import AuditLog


class TenantService:
    """Base of each service. One service holds the use cases of one kind of record."""

    def __init__(self, *, org, actor):
        self.org = org
        self.actor = actor
        self.audit = AuditLog(org=org, actor=actor)
