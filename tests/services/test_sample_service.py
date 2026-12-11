import pytest

from kitchentrace.core.enums import Provenance, Role
from kitchentrace.operations.services import SampleService
from tests.factories import BatchFactory, MealFactory, SessionFactory


@pytest.fixture
def service(org, member):
    return SampleService(org=org, actor=member(Role.STOREKEEPER))


@pytest.mark.django_db
def test_sample_without_links_is_uncertain(service, org):
    sample = service.record_sample(meal=MealFactory(org=org))
    assert sample.provenance == Provenance.UNCERTAIN
    assert sample.keeper == service.actor


@pytest.mark.django_db
def test_sample_with_batch_and_session_is_confirmed(service, org):
    sample = service.record_sample(
        meal=MealFactory(org=org),
        batch=BatchFactory(org=org),
        session=SessionFactory(org=org),
        storage_slot="T1",
    )
    assert sample.provenance == Provenance.CONFIRMED
    assert not sample.is_unlinked
