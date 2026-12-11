"""The one table that decides each permission."""

from collections.abc import Mapping
from enum import StrEnum

from kitchentrace.core.enums import Role


class Permission(StrEnum):
    RECEIVING_VIEW = "receiving.view"
    RECEIVING_CREATE = "receiving.create"
    BATCH_VIEW = "batch.view"
    BATCH_CREATE = "batch.create"
    SESSION_VIEW = "session.view"
    SESSION_CREATE = "session.create"
    SAMPLE_VIEW = "sample.view"
    SAMPLE_CREATE = "sample.create"
    TRACE_VIEW = "trace.view"
    EXCEPTION_VIEW = "exceptions.view"
    EXCEPTION_RESOLVE = "exceptions.resolve"
    INCIDENT_VIEW = "incident.view"
    INCIDENT_CREATE = "incident.create"
    INCIDENT_TRANSITION = "incident.transition"
    HOLD_MANAGE = "hold.manage"
    HOLD_CONFIRM = "hold.confirm"
    NOTIFY_SEND = "notify.send"
    EVIDENCE_VIEW = "evidence.view"
    EVIDENCE_CREATE = "evidence.create"
    REPORT_VIEW = "report.view"
    AUDIT_VIEW = "audit.view"
    USER_MANAGE = "user.manage"

    @property
    def is_write(self) -> bool:
        """True for each permission whose name does not end in `.view`."""
        return not self.value.endswith(".view")


class Policy:
    def __init__(self, table: Mapping[Permission, frozenset[Role]]):
        missing = [p.name for p in Permission if p not in table]
        if missing:
            raise ValueError(f"The policy table has no row for: {', '.join(missing)}")
        for permission, roles in table.items():
            if permission.is_write and Role.AUTHORITY_READONLY in roles:
                raise ValueError(
                    f"{permission} is a write permission, so the read-only role is refused"
                )
        self._table = {permission: frozenset(roles) for permission, roles in table.items()}

    def allows(self, role: Role | str | None, permission: Permission) -> bool:
        return role in self._table[permission] if role else False

    def roles_for(self, permission: Permission) -> frozenset[Role]:
        return self._table[permission]

    def permissions_for(self, role: Role) -> frozenset[Permission]:
        return frozenset(p for p, roles in self._table.items() if role in roles)


_KS, _SK, _SM, _FM, _IM, _AR, _OA = (
    Role.KITCHEN_STAFF,
    Role.STOREKEEPER,
    Role.SITE_MANAGER,
    Role.FOOD_SERVICE_MANAGER,
    Role.INCIDENT_MANAGER,
    Role.AUTHORITY_READONLY,
    Role.ORG_ADMIN,
)
_ALL = frozenset(Role)
_P = Permission

POLICY = Policy(
    {
        _P.RECEIVING_VIEW: frozenset({_KS, _SK, _SM, _FM, _IM, _OA}),
        _P.RECEIVING_CREATE: frozenset({_KS, _SK, _SM, _FM, _OA}),
        _P.BATCH_VIEW: frozenset({_KS, _SK, _SM, _FM, _IM, _OA}),
        _P.BATCH_CREATE: frozenset({_KS, _SK, _FM, _OA}),
        _P.SESSION_VIEW: frozenset({_KS, _SK, _SM, _FM, _IM, _OA}),
        _P.SESSION_CREATE: frozenset({_KS, _SK, _SM, _FM, _OA}),
        _P.SAMPLE_VIEW: frozenset({_KS, _SK, _SM, _FM, _IM, _OA}),
        _P.SAMPLE_CREATE: frozenset({_KS, _SK, _FM, _OA}),
        _P.TRACE_VIEW: _ALL,
        _P.EXCEPTION_VIEW: frozenset({_SK, _SM, _FM, _IM, _OA}),
        _P.EXCEPTION_RESOLVE: frozenset({_SK, _SM, _FM, _IM, _OA}),
        _P.INCIDENT_VIEW: _ALL,
        _P.INCIDENT_CREATE: frozenset({_KS, _SK, _SM, _FM, _IM, _OA}),
        _P.INCIDENT_TRANSITION: frozenset({_FM, _IM, _OA}),
        _P.HOLD_MANAGE: frozenset({_FM, _IM, _OA}),
        _P.HOLD_CONFIRM: frozenset({_KS, _SK, _SM, _FM, _IM, _OA}),
        _P.NOTIFY_SEND: frozenset({_FM, _IM, _OA}),
        _P.EVIDENCE_VIEW: _ALL,
        _P.EVIDENCE_CREATE: frozenset({_KS, _SK, _SM, _FM, _IM, _OA}),
        _P.REPORT_VIEW: frozenset({_SM, _FM, _IM, _AR, _OA}),
        _P.AUDIT_VIEW: frozenset({_SM, _FM, _IM, _AR, _OA}),
        _P.USER_MANAGE: frozenset({_OA}),
    }
)
