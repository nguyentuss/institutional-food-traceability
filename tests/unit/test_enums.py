import ast
from pathlib import Path

import pytest

from kitchentrace.core.enums import (
    Audience,
    DeliveryState,
    EvidenceKind,
    HoldState,
    IncidentState,
    LotStatus,
    Provenance,
    Role,
    ScopeKind,
)

PACKAGE = Path(__file__).resolve().parent.parent.parent / "kitchentrace"
ENUMS = [
    Role,
    Provenance,
    IncidentState,
    HoldState,
    Audience,
    EvidenceKind,
    LotStatus,
    DeliveryState,
    ScopeKind,
]


def test_enum_values_are_stable():
    assert Role.values == [
        "KITCHEN_STAFF",
        "STOREKEEPER",
        "SITE_MANAGER",
        "FOOD_SERVICE_MANAGER",
        "INCIDENT_MANAGER",
        "AUTHORITY_READONLY",
        "ORG_ADMIN",
    ]
    assert Provenance.values == [
        "CONFIRMED",
        "PROBABLE",
        "UNCERTAIN",
        "MISSING",
        "CONFLICTING",
        "OUTDATED",
    ]
    assert IncidentState.values == [
        "REPORTED",
        "UNDER_INVESTIGATION",
        "CONTAINED",
        "RESOLVED",
        "DOCUMENTED",
        "FALSE_ALARM",
    ]
    assert HoldState.values == ["PENDING", "ASSIGNED", "CONFIRMED", "ESCALATED", "RESOLVED"]
    assert Audience.values == ["INTERNAL", "SITE", "SUPPLIER", "AUTHORITY", "GROUP_REPS"]
    assert EvidenceKind.values == [
        "DELIVERY",
        "PHOTO",
        "LAB",
        "AUTHORITY",
        "NOTE",
        "VERIFICATION",
    ]
    assert LotStatus.values == ["AVAILABLE", "HELD", "USED", "DISCARDED"]
    assert DeliveryState.values == [
        "RECEIVED",
        "DUPLICATE_FLAGGED",
        "DUPLICATE_DISMISSED",
        "DUPLICATE_MERGED",
    ]


@pytest.mark.parametrize("enum", ENUMS)
def test_enum_labels_are_vietnamese(enum):
    for member in enum:
        assert str(member.label) != member.value


def test_hold_open_and_incident_active_sets():
    assert {HoldState.PENDING, HoldState.ASSIGNED, HoldState.ESCALATED} == HoldState.OPEN
    assert {
        IncidentState.REPORTED,
        IncidentState.UNDER_INVESTIGATION,
        IncidentState.CONTAINED,
    } == IncidentState.ACTIVE


def test_weakest_order():
    order = ["CONFIRMED", "PROBABLE", "UNCERTAIN", "MISSING", "CONFLICTING"]
    for position, strong in enumerate(order):
        for weak in order[position:]:
            assert Provenance.weakest(strong, weak) == Provenance(weak)
            assert Provenance.weakest(weak, strong) == Provenance(weak)
    assert Provenance.weakest("CONFIRMED", "UNCERTAIN", "PROBABLE") == Provenance.UNCERTAIN
    assert Provenance.weakest(Provenance.CONFIRMED) == Provenance.CONFIRMED


def _python_files():
    for path in PACKAGE.rglob("*.py"):
        if "migrations" in path.parts or path == PACKAGE / "core" / "enums.py":
            continue
        yield path


def test_no_bare_state_string_in_python():
    values = {value for enum in ENUMS for value in enum.values}
    found = []
    for path in _python_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and node.value in values:
                found.append(f"{path.relative_to(PACKAGE)}:{node.lineno} {node.value}")
    assert found == []
