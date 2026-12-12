from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from django.core.files.uploadedfile import UploadedFile
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from kitchentrace.core.enums import DeliveryState, LotStatus, Provenance
from kitchentrace.core.errors import DomainError, HeldLotError
from kitchentrace.core.services import TenantService
from kitchentrace.lineage.provenance import ProvenanceMachine, confirmed_fields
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
            lot = None
            if not line.rejected:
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

    @transaction.atomic
    def set_lot_code(self, lot: Lot, *, external_code: str) -> Lot:
        """Sets the supplier code. The proxy code stays."""
        code = external_code.strip()
        if lot.has_supplier_code:
            raise DomainError(_("Lô này đã có mã nhà cung cấp."))
        if not code:
            raise DomainError(_("Cần nhập mã lô của nhà cung cấp."))
        taken = (
            Lot.objects.for_org(self.org)
            .filter(supplier=lot.supplier, product=lot.product, external_code=code)
            .exclude(pk=lot.pk)
        )
        if taken.exists():
            raise DomainError(
                _("Mã «%(code)s» đã dùng cho lô khác của cùng nhà cung cấp và mặt hàng.")
                % {"code": code}
            )
        lot.external_code = code
        lot.save(update_fields=["external_code"])
        ProvenanceMachine.change(
            lot,
            Provenance.CONFIRMED,
            fields=confirmed_fields(self.actor, "lot-code"),
            actor=self.actor,
            attr=None,
            source=Provenance.MISSING,
        )
        self.audit.record("lot.set_code", lot, detail=f"mã cũ: trống; mã mới: {code}")
        return lot

    @transaction.atomic
    def settle_conflict(
        self, line: DeliveryLine, *, qty_settled: Decimal, note: str
    ) -> DeliveryLine:
        """Sets the settled quantity. Both old quantities stay."""
        if not line.has_open_conflict:
            raise DomainError(_("Dòng này không có xung đột số lượng chưa giải quyết."))
        line.qty_settled = qty_settled
        line.settle_note = note[:300]
        line.save(update_fields=["qty_settled", "settle_note"])
        ProvenanceMachine.change(
            line,
            Provenance.CONFIRMED,
            fields=confirmed_fields(self.actor, "quantity-settlement"),
            actor=self.actor,
            attr=None,
            source=Provenance.CONFLICTING,
        )
        self.audit.record(
            "line.settle",
            line,
            detail=(
                f"nhận: {line.qty_received}; hóa đơn: {line.qty_invoiced}; "
                f"chốt: {qty_settled}; ghi chú: {note}"
            ),
        )
        return line

    def _close_duplicate(self, delivery: Delivery, state: str, note: str) -> None:
        if delivery.state != DeliveryState.DUPLICATE_FLAGGED:
            raise DomainError(_("Phiếu này không còn ở trạng thái nghi trùng."))
        old_state, original = delivery.state, delivery.duplicate_of_id
        delivery.state = state
        delivery.duplicate_note = note
        delivery.save(update_fields=["state", "duplicate_note"])
        self.audit.record(
            f"delivery.{state.lower()}",
            delivery,
            detail=f"trạng thái cũ: {old_state}; phiếu gốc: {original}; ghi chú: {note}",
        )

    @transaction.atomic
    def dismiss_duplicate(self, delivery: Delivery, *, note: str) -> Delivery:
        """The delivery is not a copy. Its lots keep their status."""
        self._close_duplicate(delivery, DeliveryState.DUPLICATE_DISMISSED, note)
        ProvenanceMachine.change(
            delivery,
            Provenance.CONFIRMED,
            fields=confirmed_fields(self.actor, "duplicate-review"),
            actor=self.actor,
            attr=None,
            source=Provenance.CONFLICTING,
        )
        return delivery

    @transaction.atomic
    def merge_duplicate(self, delivery: Delivery, *, note: str) -> Delivery:
        """The delivery is a copy. Each of its lots gets the status DISCARDED."""
        lots = Lot.objects.for_org(self.org).filter(delivery_lines__delivery=delivery).distinct()
        used = [str(lot) for lot in lots.filter(batch_uses__isnull=False).distinct()]
        if used:
            raise DomainError(
                _("Không thể gộp vì lô đã dùng trong mẻ chế biến: %(batches)s.")
                % {"batches": ", ".join(used)}
            )
        if delivery.duplicate_of_id is None:
            raise DomainError(_("Phiếu này không có phiếu gốc để gộp vào."))
        self._close_duplicate(delivery, DeliveryState.DUPLICATE_MERGED, note)
        lots.update(status=LotStatus.DISCARDED)
        ProvenanceMachine.change(
            delivery,
            Provenance.OUTDATED,
            fields={"superseded_by": delivery.duplicate_of_id},
            actor=self.actor,
            attr=None,
            source=Provenance.CONFLICTING,
        )
        return delivery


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
            raise HeldLotError(
                _("Lô đang bị giữ, không thể dùng cho mẻ chế biến: %(codes)s.") % {"codes": codes}
            )
        discarded = Lot.objects.for_org(self.org).filter(
            pk__in=[lot.pk for lot in lots], status=LotStatus.DISCARDED
        )
        if discarded.exists():
            codes = ", ".join(str(lot) for lot in discarded)
            raise DomainError(f"Lô đã hủy, không thể dùng cho mẻ chế biến: {codes}.")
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

    @transaction.atomic
    def link_meal(self, meal: Meal, *, batches: Sequence[PreparationBatch]) -> Meal:
        if not batches:
            raise DomainError(_("Cần chọn ít nhất một mẻ chế biến."))
        before = list(meal.meal_batches.values_list("batch_id", flat=True))
        for batch in batches:
            MealBatch.objects.get_or_create(meal=meal, batch=batch)
        ids = ", ".join(str(batch.pk) for batch in batches)
        self.audit.record(
            "meal.link_batches", meal, detail=f"mẻ cũ: {before or 'không có'}; mẻ gắn thêm: {ids}"
        )
        return meal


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

    @transaction.atomic
    def correct_counts(
        self, session: ServingSession, *, headcount: int, roster_count: int, note: str
    ) -> ServingSession:
        old = f"số suất cũ: {session.headcount}; danh sách cũ: {session.roster_count}"
        session.headcount = headcount
        session.roster_count = roster_count
        session.headcount_mismatch = False  # save() sets the flag only if both numbers are set
        session.notes = f"{session.notes}\nĐiều chỉnh sĩ số: {note}".strip()
        session.save()
        self.audit.record("session.correct_counts", session, detail=f"{old}; ghi chú: {note}")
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

    @transaction.atomic
    def link_sample(
        self, sample: RetainedSample, *, batch: PreparationBatch, session: ServingSession
    ) -> RetainedSample:
        old = f"mẻ cũ: {sample.batch_id or 'chưa có'}; buổi cũ: {sample.session_id or 'chưa có'}"
        ProvenanceMachine.change(
            sample,
            Provenance.CONFIRMED,
            fields=confirmed_fields(self.actor, "sample-link"),
            actor=self.actor,
        )
        sample.batch, sample.session = batch, session
        sample.save(update_fields=["batch", "session"])
        self.audit.record("sample.link", sample, detail=old)
        return sample
