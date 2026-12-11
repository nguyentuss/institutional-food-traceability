from kitchentrace.accounts.models import Organization, User
from kitchentrace.evidence.audit import AuditLog


class TenantService:
    """Base of each service. One service holds the use cases of one kind of record."""

    def __init__(self, *, org: Organization, actor: User | None) -> None:
        self.org = org
        self.actor = actor
        self.audit = AuditLog(org=org, actor=actor)
