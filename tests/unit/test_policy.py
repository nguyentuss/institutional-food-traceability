import pytest

from kitchentrace.core.enums import Role
from kitchentrace.core.policy import POLICY, Permission, Policy


def _full_table():
    return {p: POLICY.roles_for(p) for p in Permission}


def test_policy_has_a_row_for_each_permission():
    table = _full_table()
    del table[Permission.HOLD_MANAGE]
    with pytest.raises(ValueError, match="HOLD_MANAGE"):
        Policy(table)


def test_policy_refuses_write_for_readonly_role():
    table = _full_table()
    table[Permission.HOLD_MANAGE] = frozenset({Role.AUTHORITY_READONLY})
    with pytest.raises(ValueError, match=r"hold\.manage"):
        Policy(table)


def test_readonly_role_has_view_permissions_only():
    granted = POLICY.permissions_for(Role.AUTHORITY_READONLY)
    assert granted
    assert all(p.value.endswith(".view") for p in granted)


def test_allows_accepts_role_text_and_refuses_unknown_role():
    assert POLICY.allows("ORG_ADMIN", Permission.USER_MANAGE)
    assert not POLICY.allows("KITCHEN_STAFF", Permission.USER_MANAGE)
    assert not POLICY.allows(None, Permission.TRACE_VIEW)
    assert not POLICY.allows("NO_SUCH_ROLE", Permission.TRACE_VIEW)


def test_incident_manager_reads_capture_lists_but_cannot_create():
    assert POLICY.allows(Role.INCIDENT_MANAGER, Permission.RECEIVING_VIEW)
    assert not POLICY.allows(Role.INCIDENT_MANAGER, Permission.RECEIVING_CREATE)
