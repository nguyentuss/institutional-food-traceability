import pytest
from django.utils import timezone

from kitchentrace.core.enums import Provenance, Role
from kitchentrace.operations.models import BatchLotUse, Meal, MealBatch
from kitchentrace.operations.services import BatchService
from tests.factories import LotFactory, MealFactory


@pytest.fixture
def service(org, member):
    return BatchService(org=org, actor=member(Role.KITCHEN_STAFF))


@pytest.mark.django_db
def test_record_batch_links_lots(service, org):
    lots = [LotFactory(org=org) for _ in range(3)]
    batch = service.record_batch(dish="Canh", kitchen="Bếp", lots=lots)
    assert BatchLotUse.objects.filter(batch=batch).count() == 3
    late = service.record_batch(dish="Trễ", kitchen="Bếp", lots=lots[:1], entered_late=True)
    assert late.lot_uses.get().provenance == Provenance.PROBABLE
    assert batch.cook == service.actor


@pytest.mark.django_db
def test_record_batch_links_meal(service, org):
    meal = MealFactory(org=org)
    batch = service.record_batch(dish="Canh", kitchen="Bếp", lots=[], meal=meal)
    assert MealBatch.objects.get(batch=batch).meal == meal


@pytest.mark.django_db
def test_record_batch_creates_meal_for_new_name(service, org):
    batch = service.record_batch(dish="Canh", kitchen="Bếp", lots=[], new_meal_name=" Cơm trưa ")
    meal = Meal.objects.get(org=org)
    assert (meal.name, meal.date) == ("Cơm trưa", timezone.localdate())
    assert list(meal.batches.all()) == [batch]


@pytest.mark.django_db
def test_record_batch_refuses_discarded_lot(service, org):
    from kitchentrace.core.enums import LotStatus
    from kitchentrace.core.errors import DomainError

    discarded = LotFactory(org=org, external_code="HUY-01", status=LotStatus.DISCARDED)
    with pytest.raises(DomainError):
        service.record_batch(dish="Canh", kitchen="Bếp", lots=[discarded])
    assert not BatchLotUse.objects.filter(lot=discarded).exists()
