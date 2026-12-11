import pytest

from kitchentrace.core.enums import DeliveryState
from kitchentrace.operations.models import (
    Delivery,
    DeliveryLine,
    Lot,
    Meal,
    PreparationBatch,
    RetainedSample,
    ServingSession,
)
from kitchentrace.operations.queries import ExceptionQueue


@pytest.mark.django_db
def test_exception_queue_counts(seeded):
    old_queries = {
        "lots_without_code": Lot.objects.for_org(seeded).filter(external_code__isnull=True),
        "unlinked_samples": RetainedSample.objects.for_org(seeded).unlinked(),
        "open_conflicts": DeliveryLine.objects.for_org(seeded).open_conflicts(),
        "flagged_duplicates": Delivery.objects.for_org(seeded).filter(
            state=DeliveryState.DUPLICATE_FLAGGED
        ),
        "headcount_mismatches": ServingSession.objects.for_org(seeded).filter(
            headcount_mismatch=True
        ),
        "late_batches": PreparationBatch.objects.for_org(seeded).filter(entered_late=True),
        "meals_without_batch": Meal.objects.for_org(seeded).filter(batches__isnull=True),
    }
    counts = ExceptionQueue(seeded).counts()
    assert counts == {name: query.count() for name, query in old_queries.items()}
    assert sum(counts.values()) > 0


@pytest.mark.django_db
def test_exception_queue_ignores_other_organizations(seeded, other_org):
    assert sum(ExceptionQueue(other_org).counts().values()) == 0
