from enum import Enum

from django.http import HttpRequest

from kitchentrace.core.enums import (
    Audience,
    DeliveryState,
    EvidenceKind,
    HoldState,
    IncidentState,
    LotStatus,
    Provenance,
    Role,
)
from kitchentrace.core.policy import POLICY, Permission


def enums(request: HttpRequest) -> dict[str, type[Enum]]:
    return {
        "Role": Role,
        "Provenance": Provenance,
        "IncidentState": IncidentState,
        "HoldState": HoldState,
        "Audience": Audience,
        "DeliveryState": DeliveryState,
        "LotStatus": LotStatus,
        "EvidenceKind": EvidenceKind,
    }


def permissions(request: HttpRequest) -> dict[str, dict[str, bool]]:
    """`can.NAME` is True for a permission that the policy gives to the role of the request."""
    membership = getattr(request, "membership", None)
    role = membership.role if membership else None
    return {"can": {p.name: POLICY.allows(role, p) for p in Permission}}
