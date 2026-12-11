import pytest
from django.core.files.base import ContentFile

from kitchentrace.core.enums import Role
from tests.factories import (
    BatchFactory,
    BatchLotUseFactory,
    DeliveryFactory,
    DeliveryLineFactory,
    EvidenceFactory,
    HoldFactory,
    IncidentFactory,
    LotFactory,
    MealBatchFactory,
    SampleFactory,
    SessionFactory,
    SessionMealFactory,
)


@pytest.fixture
def route_objects(org, member):
    """One object of each fixture name that a `Route` can ask for, all in `org`."""
    lot = LotFactory(org=org)
    batch = BatchFactory(org=org)
    BatchLotUseFactory(batch=batch, lot=lot)
    session = SessionFactory(org=org)
    meal_batch = MealBatchFactory(batch=batch, meal__org=org)
    SessionMealFactory(session=session, meal=meal_batch.meal)
    incident = IncidentFactory(org=org)
    hold = HoldFactory(org=org, incident=incident, scope_lot=lot)
    hold.evidence_file.save("a.png", ContentFile(b"\x89PNG\r\n\x1a\nx"))
    evidence = EvidenceFactory(org=org, incident=incident)
    evidence.file.save("a.png", ContentFile(b"\x89PNG\r\n\x1a\nx"))
    line = DeliveryLineFactory(delivery=DeliveryFactory(org=org))
    line.photo.save("a.png", ContentFile(b"\x89PNG\r\n\x1a\nx"))
    return {
        "lot": lot,
        "session": session,
        "meal": meal_batch.meal,
        "incident": incident,
        "hold": hold,
        "evidence": evidence,
        "line": line,
        "lot_pk": lot,
        "sample": SampleFactory(org=org),
        "delivery": line.delivery,
        "meal_pk": meal_batch.meal,
        "session_pk": session,
        "account": member(Role.STOREKEEPER),
    }
