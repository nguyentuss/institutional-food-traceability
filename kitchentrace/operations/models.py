from typing import Any, Self

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from kitchentrace.accounts.models import Organization
from kitchentrace.core.enums import DeliveryState, LotStatus, Provenance
from kitchentrace.core.models import SameOrgMixin, TenantModel, TenantQuerySet
from kitchentrace.evidence.storage import evidence_path, private_storage


class DeliveryLineQuerySet(models.QuerySet):
    def for_org(self, org: Organization) -> Self:
        return self.filter(delivery__org=org)

    def open_conflicts(self) -> Self:
        """Lines whose invoiced quantity differs from the received quantity and is not settled."""
        return self.filter(qty_invoiced__isnull=False, qty_settled__isnull=True).exclude(
            qty_invoiced=F("qty_received")
        )


class RetainedSampleQuerySet(TenantQuerySet):
    def unlinked(self) -> Self:
        return self.filter(Q(batch__isnull=True) | Q(session__isnull=True))


class BatchLotUseQuerySet(models.QuerySet):
    def for_org(self, org: Organization) -> Self:
        return self.filter(batch__org=org)


class MealBatchQuerySet(models.QuerySet):
    def for_org(self, org: Organization) -> Self:
        return self.filter(meal__org=org)


class SessionMealQuerySet(models.QuerySet):
    def for_org(self, org: Organization) -> Self:
        return self.filter(session__org=org)


class Supplier(TenantModel):
    canonical_name = models.CharField(max_length=200)
    external_ids = models.JSONField(default=list, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["org", "canonical_name"], name="supplier_org_canonical_name_uniq"
            )
        ]

    def __str__(self) -> str:
        return self.canonical_name


class SupplierAlias(TenantModel):
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, related_name="aliases")
    alias = models.CharField(max_length=200)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["org", "alias"], name="supplier_alias_org_alias_uniq")
        ]

    def __str__(self) -> str:
        return f"{self.alias} -> {self.supplier}"


class Product(TenantModel):
    name = models.CharField(max_length=200)
    unit_options = models.JSONField(default=list, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["org", "name"], name="product_org_name_uniq")
        ]

    def __str__(self) -> str:
        return self.name


class Lot(TenantModel):
    is_held: bool  # set by `lot_options`
    is_selected: bool  # set by `lot_options`
    is_visible: bool  # set by `lot_options`

    supplier = models.ForeignKey(
        Supplier, on_delete=models.SET_NULL, null=True, blank=True, related_name="lots"
    )
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="lots")
    external_code = models.CharField(max_length=200, null=True, blank=True)
    proxy_code = models.CharField(max_length=200, null=True, blank=True)
    status = models.CharField(max_length=20, choices=LotStatus.choices, default=LotStatus.AVAILABLE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(external_code__isnull=False) | Q(proxy_code__isnull=False),
                name="lot_has_a_code",
            )
        ]

    @property
    def code(self) -> str | None:
        return self.external_code or self.proxy_code

    @property
    def has_supplier_code(self) -> bool:
        return bool(self.external_code)

    def __str__(self) -> str:
        return self.code or f"LOT-{self.pk}"


class Delivery(TenantModel):
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="deliveries")
    received_at = models.DateTimeField(default=timezone.now)
    receiver = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    invoice_ref = models.CharField(max_length=200, blank=True)
    state = models.CharField(
        max_length=24, choices=DeliveryState.choices, default=DeliveryState.RECEIVED
    )
    duplicate_of = models.ForeignKey("self", on_delete=models.SET_NULL, null=True, blank=True)
    duplicate_note = models.TextField(blank=True)

    def __str__(self) -> str:
        return f"{self.supplier} {self.received_at:%Y-%m-%d} {self.invoice_ref}"


class DeliveryLine(SameOrgMixin, models.Model):
    objects = DeliveryLineQuerySet.as_manager()

    delivery = models.ForeignKey(Delivery, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    qty_received = models.DecimalField(max_digits=10, decimal_places=2)
    qty_invoiced = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    qty_settled = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    settle_note = models.CharField(max_length=300, blank=True)
    unit = models.CharField(max_length=20, default="kg")
    lot = models.ForeignKey(
        Lot, on_delete=models.SET_NULL, null=True, blank=True, related_name="delivery_lines"
    )
    rejected = models.BooleanField(default=False)
    reject_reason = models.CharField(max_length=300, blank=True)
    photo = models.FileField(
        upload_to=evidence_path, storage=private_storage, null=True, blank=True
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(qty_received__gte=0), name="deliveryline_qty_received_gte_0"
            )
        ]

    @property
    def has_open_conflict(self) -> bool:
        return (
            self.qty_invoiced is not None
            and self.qty_invoiced != self.qty_received
            and self.qty_settled is None
        )

    def __str__(self) -> str:
        return f"{self.product} {self.qty_received}{self.unit}"


class PreparationBatch(TenantModel):
    dish = models.CharField(max_length=200)
    kitchen = models.CharField(max_length=200, default="Bếp trung tâm")
    started_at = models.DateTimeField(default=timezone.now)
    cook = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    notes = models.TextField(blank=True)
    entered_late = models.BooleanField(default=False)
    lots = models.ManyToManyField(Lot, through="BatchLotUse", related_name="batches")

    def __str__(self) -> str:
        return f"{self.dish} {self.started_at:%m-%d %H:%M}"


class BatchLotUse(SameOrgMixin, models.Model):
    objects = BatchLotUseQuerySet.as_manager()

    batch = models.ForeignKey(PreparationBatch, on_delete=models.CASCADE, related_name="lot_uses")
    lot = models.ForeignKey(Lot, on_delete=models.PROTECT, related_name="batch_uses")
    qty_used = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    provenance = models.CharField(
        max_length=20, choices=Provenance.choices, default=Provenance.CONFIRMED
    )
    basis = models.CharField(max_length=300, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["batch", "lot"], name="batchlotuse_batch_lot_uniq")
        ]


class Meal(TenantModel):
    name = models.CharField(max_length=200)
    date = models.DateField(default=timezone.localdate)
    batches = models.ManyToManyField(PreparationBatch, through="MealBatch", related_name="meals")

    def __str__(self) -> str:
        return f"{self.name} {self.date}"


class MealBatch(SameOrgMixin, models.Model):
    objects = MealBatchQuerySet.as_manager()

    meal = models.ForeignKey(Meal, on_delete=models.CASCADE, related_name="meal_batches")
    batch = models.ForeignKey(
        PreparationBatch, on_delete=models.CASCADE, related_name="meal_batches"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["meal", "batch"], name="mealbatch_meal_batch_uniq")
        ]


class ServingLocation(TenantModel):
    name = models.CharField(max_length=200)

    def __str__(self) -> str:
        return self.name


class ServingSession(TenantModel):
    location = models.ForeignKey(ServingLocation, on_delete=models.PROTECT, related_name="sessions")
    date = models.DateField(default=timezone.localdate)
    slot = models.CharField(max_length=50, default="trưa")
    roster_ref = models.CharField(max_length=200, blank=True)
    headcount = models.PositiveIntegerField(default=0)
    roster_count = models.PositiveIntegerField(default=0)
    headcount_mismatch = models.BooleanField(default=False)
    notes = models.TextField(blank=True)
    meals = models.ManyToManyField(Meal, through="SessionMeal", related_name="sessions")

    def save(self, *a: Any, **kw: Any) -> None:
        if self.roster_count and self.headcount:
            self.headcount_mismatch = abs(self.headcount - self.roster_count) > max(
                5, int(self.roster_count * 0.05)
            )
        super().save(*a, **kw)

    def __str__(self) -> str:
        return f"{self.location} {self.date} {self.slot}"


class SessionMeal(SameOrgMixin, models.Model):
    objects = SessionMealQuerySet.as_manager()

    session = models.ForeignKey(
        ServingSession, on_delete=models.CASCADE, related_name="session_meals"
    )
    meal = models.ForeignKey(Meal, on_delete=models.CASCADE, related_name="session_meals")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["session", "meal"], name="sessionmeal_session_meal_uniq"
            )
        ]


class RetainedSample(TenantModel):
    objects = RetainedSampleQuerySet.as_manager()  # type: ignore[misc]  # a manager override

    meal = models.ForeignKey(Meal, on_delete=models.PROTECT, related_name="samples")
    batch = models.ForeignKey(
        PreparationBatch, on_delete=models.SET_NULL, null=True, blank=True, related_name="samples"
    )
    session = models.ForeignKey(
        ServingSession, on_delete=models.SET_NULL, null=True, blank=True, related_name="samples"
    )
    taken_at = models.DateTimeField(default=timezone.now)
    keeper = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    storage_slot = models.CharField(max_length=100, blank=True)
    provenance = models.CharField(
        max_length=20, choices=Provenance.choices, default=Provenance.CONFIRMED
    )

    @property
    def is_unlinked(self) -> bool:
        return self.batch is None or self.session is None

    def __str__(self) -> str:
        return f"Mẫu {self.meal} @ {self.storage_slot}"


class ProvenanceChange(TenantModel):
    """One change of a provenance value. A computed value has a change row but no stored column."""

    content_type = models.ForeignKey(ContentType, on_delete=models.PROTECT)
    object_id = models.PositiveBigIntegerField()
    target = GenericForeignKey("content_type", "object_id")
    from_state = models.CharField(max_length=20, choices=Provenance.choices, blank=True)
    to_state = models.CharField(max_length=20, choices=Provenance.choices)
    fields = models.JSONField(default=dict)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
