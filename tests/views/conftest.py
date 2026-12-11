import pytest

from tests.factories import (
    BatchFactory,
    BatchLotUseFactory,
    HoldFactory,
    IncidentFactory,
    LotFactory,
    MealBatchFactory,
    SessionFactory,
    SessionMealFactory,
)


@pytest.fixture
def route_objects(org):
    """One object of each fixture name that a `Route` can ask for, all in `org`."""
    lot = LotFactory(org=org)
    batch = BatchFactory(org=org)
    BatchLotUseFactory(batch=batch, lot=lot)
    session = SessionFactory(org=org)
    meal_batch = MealBatchFactory(batch=batch, meal__org=org)
    SessionMealFactory(session=session, meal=meal_batch.meal)
    incident = IncidentFactory(org=org)
    hold = HoldFactory(org=org, incident=incident, scope_lot=lot)
    return {
        "lot": lot,
        "session": session,
        "meal": meal_batch.meal,
        "incident": incident,
        "hold": hold,
    }
