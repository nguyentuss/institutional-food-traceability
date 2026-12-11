from django.conf import settings
from django.db import models
from django.utils import timezone

from kitchentrace.accounts.models import Organization, OrgManager
from kitchentrace.core.literals import PROVENANCE


class Supplier(models.Model):
    objects = OrgManager()
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="suppliers")
    canonical_name = models.CharField(max_length=200)
    external_ids = models.JSONField(default=list, blank=True)

    class Meta:
        unique_together = [("org", "canonical_name")]

    def __str__(self):
        return self.canonical_name


class SupplierAlias(models.Model):
    objects = OrgManager()
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="supplier_aliases")
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, related_name="aliases")
    alias = models.CharField(max_length=200)

    class Meta:
        unique_together = [("org", "alias")]

    def __str__(self):
        return f"{self.alias} -> {self.supplier}"


class Product(models.Model):
    objects = OrgManager()
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="products")
    name = models.CharField(max_length=200)
    unit_options = models.JSONField(default=list, blank=True)

    class Meta:
        unique_together = [("org", "name")]

    def __str__(self):
        return self.name


class Lot(models.Model):
    objects = OrgManager()
    STATUS = [
        ("AVAILABLE", "AVAILABLE"),
        ("HELD", "HELD"),
        ("USED", "USED"),
        ("DISCARDED", "DISCARDED"),
    ]
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="lots")
    supplier = models.ForeignKey(
        Supplier, on_delete=models.SET_NULL, null=True, blank=True, related_name="lots"
    )
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="lots")
    external_code = models.CharField(max_length=200, null=True, blank=True)
    proxy_code = models.CharField(max_length=200, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default="AVAILABLE")
    created_at = models.DateTimeField(auto_now_add=True)

    def code(self):
        return self.external_code or self.proxy_code or f"LOT-{self.pk}"

    def is_missing(self):
        return not self.external_code

    def __str__(self):
        return self.code()


class Delivery(models.Model):
    objects = OrgManager()
    STATE = [("RECEIVED", "RECEIVED"), ("DUPLICATE_FLAGGED", "DUPLICATE_FLAGGED")]
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="deliveries")
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, related_name="deliveries")
    received_at = models.DateTimeField(default=timezone.now)
    receiver = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    invoice_ref = models.CharField(max_length=200, blank=True)
    state = models.CharField(max_length=20, choices=STATE, default="RECEIVED")
    duplicate_of = models.ForeignKey("self", on_delete=models.SET_NULL, null=True, blank=True)
    resolution = models.TextField(blank=True)

    def __str__(self):
        return f"{self.supplier} {self.received_at:%Y-%m-%d} {self.invoice_ref}"


class DeliveryLine(models.Model):
    delivery = models.ForeignKey(Delivery, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    qty = models.DecimalField(max_digits=10, decimal_places=2)
    unit = models.CharField(max_length=20, default="kg")
    lot = models.ForeignKey(
        Lot, on_delete=models.SET_NULL, null=True, blank=True, related_name="delivery_lines"
    )
    rejected = models.BooleanField(default=False)
    reject_reason = models.CharField(max_length=300, blank=True)
    photo = models.ImageField(upload_to="delivery/", null=True, blank=True)
    resolution = models.CharField(max_length=300, blank=True)

    def __str__(self):
        return f"{self.product} {self.qty}{self.unit}"


class PreparationBatch(models.Model):
    objects = OrgManager()
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="batches")
    dish = models.CharField(max_length=200)
    kitchen = models.CharField(max_length=200, default="Bếp trung tâm")
    started_at = models.DateTimeField(default=timezone.now)
    cook = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    notes = models.TextField(blank=True)
    entered_late = models.BooleanField(default=False)
    lots = models.ManyToManyField(Lot, through="BatchLotUse", related_name="batches")

    def __str__(self):
        return f"{self.dish} {self.started_at:%m-%d %H:%M}"


class BatchLotUse(models.Model):
    batch = models.ForeignKey(PreparationBatch, on_delete=models.CASCADE, related_name="lot_uses")
    lot = models.ForeignKey(Lot, on_delete=models.CASCADE, related_name="batch_uses")
    qty_used = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    provenance = models.CharField(
        max_length=20, choices=[(p, p) for p in PROVENANCE], default="CONFIRMED"
    )
    basis = models.CharField(max_length=300, blank=True)

    class Meta:
        unique_together = [("batch", "lot")]


class Meal(models.Model):
    objects = OrgManager()
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="meals")
    name = models.CharField(max_length=200)
    date = models.DateField(default=timezone.now)
    batches = models.ManyToManyField(PreparationBatch, through="MealBatch", related_name="meals")

    def __str__(self):
        return f"{self.name} {self.date}"


class MealBatch(models.Model):
    meal = models.ForeignKey(Meal, on_delete=models.CASCADE, related_name="meal_batches")
    batch = models.ForeignKey(
        PreparationBatch, on_delete=models.CASCADE, related_name="meal_batches"
    )

    class Meta:
        unique_together = [("meal", "batch")]


class ServingLocation(models.Model):
    objects = OrgManager()
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="locations")
    name = models.CharField(max_length=200)

    def __str__(self):
        return self.name


class ServingSession(models.Model):
    objects = OrgManager()
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="sessions")
    location = models.ForeignKey(ServingLocation, on_delete=models.CASCADE, related_name="sessions")
    date = models.DateField(default=timezone.now)
    slot = models.CharField(max_length=50, default="trưa")
    roster_ref = models.CharField(max_length=200, blank=True)
    headcount = models.PositiveIntegerField(default=0)
    roster_count = models.PositiveIntegerField(default=0)
    headcount_mismatch = models.BooleanField(default=False)
    notes = models.TextField(blank=True)
    meals = models.ManyToManyField(Meal, through="SessionMeal", related_name="sessions")

    def save(self, *a, **kw):
        if self.roster_count and self.headcount:
            self.headcount_mismatch = abs(self.headcount - self.roster_count) > max(
                5, int(self.roster_count * 0.05)
            )
        super().save(*a, **kw)

    def __str__(self):
        return f"{self.location} {self.date} {self.slot}"


class SessionMeal(models.Model):
    session = models.ForeignKey(
        ServingSession, on_delete=models.CASCADE, related_name="session_meals"
    )
    meal = models.ForeignKey(Meal, on_delete=models.CASCADE, related_name="session_meals")

    class Meta:
        unique_together = [("session", "meal")]


class RetainedSample(models.Model):
    objects = OrgManager()
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="samples")
    meal = models.ForeignKey(Meal, on_delete=models.CASCADE, related_name="samples")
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
    verification_state = models.CharField(
        max_length=20, choices=[(p, p) for p in PROVENANCE], default="CONFIRMED"
    )

    @property
    def is_unlinked(self):
        return self.batch is None or self.session is None

    def __str__(self):
        return f"Mẫu {self.meal} @ {self.storage_slot}"
