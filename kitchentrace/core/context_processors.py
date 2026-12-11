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


def enums(request):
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
