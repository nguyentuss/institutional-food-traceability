from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from django.core.files.uploadedfile import UploadedFile
from django.db import transaction
from django.utils import timezone

from kitchentrace.core.enums import DeliveryState, LotStatus, Provenance
from kitchentrace.core.errors import HeldLotError
from kitchentrace.core.services import TenantService
from kitchentrace.operations.models import (
    BatchLotUse,
    Delivery,
    DeliveryLine,
    Lot,
    Meal,
    MealBatch,
    PreparationBatch,
    Product,
    RetainedSample,
    ServingLocation,
    ServingSession,
    SessionMeal,
    Supplier,
)


@dataclass(frozen=True)
class DeliveryLineInput:
    product_name: str
    qty_received: Decimal
    unit: str = "kg"
    qty_invoiced: Decimal | None = None
    lot_code: str = ""  # supplier lot code. Empty means: create a proxy code
    rejected: bool = False
    reject_reason: str = ""
    photo: UploadedFile | None = None


class ReceivingService(TenantService):
    @transaction.atomic
    def record_delivery(
        self,
        *,
        supplier: Supplier,
        invoice_ref: str,
        lines: Sequence[DeliveryLineInput],
        received_at: datetime | None = None,
    ) -> Delivery:
        received_at = received_at or timezone.now()
        original = self.find_duplicate(
            supplier=supplier, received_on=timezone.localtime(received_at).date(), lines=lines
        )
        delivery = Delivery.objects.create(
            org=self.org,
            supplier=supplier,
            invoice_ref=invoice_ref,
            receiver=self.actor,
            received_at=received_at,
        )
        for number, line in enumerate(lines, start=1):
            product, _ = Product.objects.get_or_create(
                org=self.org, name=line.product_name, defaults={"unit_options": [line.unit]}
            )
            lot = Lot.objects.create(
                org=self.org,
                supplier=supplier,
                product=product,
                external_code=line.lot_code or None,
                proxy_code=None if line.lot_code else f"PROXY-{delivery.pk}-{number:02d}",
            )
            DeliveryLine.objects.create(
                delivery=delivery,
                product=product,
                qty_received=line.qty_received,
                qty_invoiced=line.qty_invoiced,
                unit=line.unit,
                lot=lot,
                rejected=line.rejected,
                reject_reason=line.reject_reason,
                photo=line.photo,
            )
        if original is not None:
            delivery.state = DeliveryState.DUPLICATE_FLAGGED
            delivery.duplicate_of = original
            delivery.save(update_fields=["state", "duplicate_of"])
        self.audit.record(
            "delivery.create", delivery, detail=f"{supplier} {invoice_ref} ({len(lines)} lines)"
        )
        return delivery

    def find_duplicate(
        self, *, supplier: Supplier, received_on: date, lines: Sequence[DeliveryLineInput]
    ) -> Delivery | None:
        wanted = Counter(
            (line.product_name.lower(), line.qty_received, line.unit) for line in lines
        )
        earlier = (
            Delivery.objects.for_org(self.org)
            .filter(supplier=supplier, received_at__date=received_on)
            .prefetch_related("lines__product")
            .order_by("pk")
        )
        for delivery in earlier:
            have = Counter(
                (line.product.name.lower(), line.qty_received, line.unit)
                for line in delivery.lines.all()
            )
            if have == wanted:
                return delivery
        return None


class BatchService(TenantService):
    @transaction.atomic
    def record_batch(
        self,
        *,
        dish: str,
        kitchen: str,
        lots: Sequence[Lot],
        notes: str = "",
        entered_late: bool = False,
        started_at: datetime | None = None,
        meal: Meal | None = None,
        new_meal_name: str = "",
    ) -> PreparationBatch:
        """Links the batch to `meal`, or to a new meal with `new_meal_name` and today's local date.
        Raises HeldLotError for a lot with the status HELD."""
        held = Lot.objects.for_org(self.org).filter(
            pk__in=[lot.pk for lot in lots], status=LotStatus.HELD
        )
        if held.exists():
            codes = ", ".join(str(lot) for lot in held)
            raise HeldLotError(f"Lô đang bị giữ, không thể dùng cho mẻ chế biến: {codes}.")
        batch = PreparationBatch.objects.create(
            org=self.org,
            dish=dish,
            kitchen=kitchen,
            notes=notes,
            entered_late=entered_late,
            started_at=started_at or timezone.now(),
            cook=self.actor,
        )
        provenance = Provenance.PROBABLE if entered_late else Provenance.CONFIRMED
        basis = "back-fill (late)" if entered_late else "entered at prep"
        for lot in lots:
            BatchLotUse.objects.create(batch=batch, lot=lot, provenance=provenance, basis=basis)
        if new_meal_name.strip():
            meal = Meal.objects.create(
                org=self.org, name=new_meal_name.strip(), date=timezone.localdate()
            )
        if meal is not None:
            MealBatch.objects.create(meal=meal, batch=batch)
        self.audit.record("batch.create", batch, detail=dish)
        return batch


class SessionService(TenantService):
    @transaction.atomic
    def record_session(
        self,
        *,
        location: ServingLocation,
        date: date,
        slot: str,
        roster_ref: str,
        headcount: int,
        roster_count: int,
        meals: Sequence[Meal],
        notes: str = "",
    ) -> ServingSession:
        session = ServingSession.objects.create(
            org=self.org,
            location=location,
            date=date,
            slot=slot,
            roster_ref=roster_ref,
            headcount=headcount,
            roster_count=roster_count,
            notes=notes,
        )
        for meal in meals:
            SessionMeal.objects.create(session=session, meal=meal)
        self.audit.record("session.create", session, detail=str(session))
        return session


class SampleService(TenantService):
    @transaction.atomic
    def record_sample(
        self,
        *,
        meal: Meal,
        batch: PreparationBatch | None = None,
        session: ServingSession | None = None,
        storage_slot: str = "",
    ) -> RetainedSample:
        linked = batch is not None and session is not None
        sample = RetainedSample.objects.create(
            org=self.org,
            meal=meal,
            batch=batch,
            session=session,
            storage_slot=storage_slot,
            keeper=self.actor,
            provenance=Provenance.CONFIRMED if linked else Provenance.UNCERTAIN,
        )
        self.audit.record("sample.create", sample, detail=str(sample))
        return sample
