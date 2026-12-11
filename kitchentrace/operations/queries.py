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

QUERY_NAMES = (
    "lots_without_code",
    "unlinked_samples",
    "open_conflicts",
    "flagged_duplicates",
    "headcount_mismatches",
    "late_batches",
    "meals_without_batch",
)


class ExceptionQueue:
    """The one home of the seven exception queries."""

    def __init__(self, org):
        self.org = org

    def lots_without_code(self):
        return Lot.objects.for_org(self.org).filter(external_code__isnull=True)

    def unlinked_samples(self):
        return RetainedSample.objects.for_org(self.org).unlinked()

    def open_conflicts(self):
        return DeliveryLine.objects.for_org(self.org).open_conflicts()

    def flagged_duplicates(self):
        return Delivery.objects.for_org(self.org).filter(state=DeliveryState.DUPLICATE_FLAGGED)

    def headcount_mismatches(self):
        return ServingSession.objects.for_org(self.org).filter(headcount_mismatch=True)

    def late_batches(self):
        return PreparationBatch.objects.for_org(self.org).filter(entered_late=True)

    def meals_without_batch(self):
        return Meal.objects.for_org(self.org).filter(batches__isnull=True)

    def counts(self) -> dict[str, int]:
        return {name: getattr(self, name)().count() for name in QUERY_NAMES}
