from datetime import date

import pytest

from kitchentrace.core.enums import Role
from kitchentrace.evidence.models import AuditEntry
from kitchentrace.operations.services import SessionService
from tests.factories import LocationFactory, MealFactory


@pytest.fixture
def record(org, member):
    service = SessionService(org=org, actor=member(Role.SITE_MANAGER))
    location = LocationFactory(org=org)

    def make(headcount, roster_count, meals=()):
        return service.record_session(
            location=location,
            date=date(2026, 9, 10),
            slot="trưa",
            roster_ref="R",
            headcount=headcount,
            roster_count=roster_count,
            meals=meals,
        )

    return make


@pytest.mark.django_db
def test_record_session_sets_mismatch(record):
    assert not record(1062, 1100).headcount_mismatch
    assert record(900, 1100).headcount_mismatch


@pytest.mark.django_db
def test_record_session_links_meals_and_audits(record, org):
    meals = [MealFactory(org=org), MealFactory(org=org)]
    session = record(100, 100, meals)
    assert set(session.meals.all()) == set(meals)
    assert AuditEntry.objects.get(org=org).action == "session.create"
