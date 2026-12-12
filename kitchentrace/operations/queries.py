from collections.abc import Iterable
from datetime import timedelta
from typing import Any

from django.db.models import Q, QuerySet
from django.utils import timezone

from kitchentrace.accounts.models import Organization
from kitchentrace.core.enums import DeliveryState, LotStatus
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

    def __init__(self, org: Organization) -> None:
        self.org = org

    def lots_without_code(self) -> QuerySet[Lot]:
        return Lot.objects.for_org(self.org).filter(external_code__isnull=True)

    def unlinked_samples(self) -> QuerySet[RetainedSample]:
        return RetainedSample.objects.for_org(self.org).unlinked()

    def open_conflicts(self) -> QuerySet[DeliveryLine]:
        return DeliveryLine.objects.for_org(self.org).open_conflicts()

    def flagged_duplicates(self) -> QuerySet[Delivery]:
        return Delivery.objects.for_org(self.org).filter(state=DeliveryState.DUPLICATE_FLAGGED)

    def headcount_mismatches(self) -> QuerySet[ServingSession]:
        return ServingSession.objects.for_org(self.org).filter(headcount_mismatch=True)

    def late_batches(self) -> QuerySet[PreparationBatch]:
        return PreparationBatch.objects.for_org(self.org).filter(entered_late=True)

    def meals_without_batch(self) -> QuerySet[Meal]:
        return Meal.objects.for_org(self.org).filter(batches__isnull=True)

    def counts(self) -> dict[str, int]:
        return {name: getattr(self, name)().count() for name in QUERY_NAMES}


LOT_WINDOW_DAYS = 3
LOT_LIMIT = 60


def lot_options(
    org: Organization, *, q: str = "", selected: Iterable[Any] = (), allow_held: bool = False
) -> list[Lot]:
    """The lots for the batch form. Each lot has `is_selected`, `is_held` and `is_visible`.

    Without `q`, the list holds the lots of the last three days. With `q`, it holds the lots of any
    day that match the lot code, the product name, or the supplier name. A selected lot stays in the list
    so that the form still posts it, but a selected lot that does not match `q` has `is_visible` false.
    A held lot cannot be chosen for a batch, but `allow_held` lets an incident choose it.
    """
    q = q.strip()
    chosen = {int(pk) for pk in selected if str(pk).isdigit()}
    if q:
        wanted = (
            Q(external_code__icontains=q)
            | Q(proxy_code__icontains=q)
            | Q(product__name__icontains=q)
            | Q(supplier__canonical_name__icontains=q)
        )
    else:
        since = timezone.localdate() - timedelta(days=LOT_WINDOW_DAYS - 1)
        wanted = Q(created_at__date__gte=since)
    base = (
        Lot.objects.for_org(org)
        .exclude(status=LotStatus.DISCARDED)
        .select_related("product", "supplier")
        .order_by("-created_at", "-pk")
    )
    lots = list(base.filter(pk__in=chosen)) + list(
        base.filter(wanted).exclude(pk__in=chosen)[:LOT_LIMIT]
    )
    matching = set(base.filter(wanted, pk__in=chosen).values_list("pk", flat=True)) if q else chosen
    for lot in lots:
        lot.is_visible = lot.pk in matching or lot.pk not in chosen
        lot.is_held = lot.status == LotStatus.HELD
        lot.is_selected = lot.pk in chosen and (allow_held or not lot.is_held)
    return lots
