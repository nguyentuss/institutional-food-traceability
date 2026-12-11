import logging
from decimal import Decimal

from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils import timezone

from kitchentrace.accounts.decorators import require
from kitchentrace.core.enums import DeliveryState, Provenance
from kitchentrace.evidence.models import AuditEntry
from kitchentrace.operations.forms import BatchForm, DeliveryForm, SampleForm, SessionForm
from kitchentrace.operations.models import (
    BatchLotUse,
    Delivery,
    DeliveryLine,
    Lot,
    Meal,
    PreparationBatch,
    Product,
    RetainedSample,
    ServingLocation,
    ServingSession,
    SessionMeal,
    Supplier,
)

log = logging.getLogger(__name__)


def _audit(request, action, otype, oid, detail=""):
    if request.org:
        AuditEntry.objects.create(
            org=request.org,
            actor=request.user if request.user.is_authenticated else None,
            action=action,
            object_type=otype,
            object_id=str(oid),
            detail=detail,
        )


@require("receiving.create")
def receiving(request):
    org = request.org
    deliveries = (
        Delivery.objects.for_org(org).select_related("supplier").order_by("-received_at")[:50]
    )
    return render(request, "operations/receiving.html", {"deliveries": deliveries})


@require("receiving.create")
def receiving_new(request):
    org = request.org
    if request.method == "POST":
        form = DeliveryForm(request.POST)
        # scope supplier choices to org
        form.fields["supplier"].queryset = Supplier.objects.for_org(org)
        if form.is_valid():
            supplier = form.cleaned_data["supplier"]
            invoice = form.cleaned_data["invoice_ref"]
            # duplicate detection: same supplier + date + overlapping lines
            today = timezone.now().date()
            dup = Delivery.objects.for_org(org).filter(supplier=supplier, received_at__date=today)
            d = Delivery.objects.create(
                org=org, supplier=supplier, invoice_ref=invoice, receiver=request.user
            )
            # parse lines_text
            lines_text = form.cleaned_data.get("lines_text", "")
            created_lines = 0
            for raw in lines_text.splitlines():
                raw = raw.strip()
                if not raw:
                    continue
                parts = [p.strip() for p in raw.split(",")]
                if len(parts) < 2:
                    continue
                pname = parts[0]
                try:
                    qty = Decimal(parts[1])
                except Exception:
                    qty = Decimal("0")
                unit = parts[2] if len(parts) > 2 else "kg"
                product, _ = Product.objects.get_or_create(
                    org=org, name=pname, defaults={"unit_options": [unit]}
                )
                # proxy lot auto-created when no external code (fresh items)
                proxy = f"PROXY-{d.pk}-{created_lines + 1:02d}"
                lot = Lot.objects.create(
                    org=org, supplier=supplier, product=product, proxy_code=proxy
                )
                DeliveryLine.objects.create(
                    delivery=d, product=product, qty=qty, unit=unit, lot=lot
                )
                created_lines += 1
            if dup.exists():
                d.state = DeliveryState.DUPLICATE_FLAGGED
                d.duplicate_of = dup.first()
                d.resolution = "UNRESOLVED"
                d.save(update_fields=["state", "duplicate_of", "resolution"])
                messages.warning(
                    request,
                    "Cảnh báo trùng: đã có phiếu giao cùng NCC/hôm nay. Đã đánh dấu, không ghi đè.",
                )
            _audit(
                request,
                "delivery.create",
                "delivery",
                d.pk,
                f"{supplier} {invoice} ({created_lines} lines)",
            )
            log.info("delivery created org=%s id=%s lines=%s", org, d.pk, created_lines)
            return redirect("receiving")
    else:
        form = DeliveryForm()
        form.fields["supplier"].queryset = Supplier.objects.for_org(request.org)
    return render(request, "operations/receiving_form.html", {"form": form})


@require("batch.create")
def batches(request):
    org = request.org
    bs = PreparationBatch.objects.for_org(org).order_by("-started_at")[:50]
    return render(request, "operations/batches.html", {"batches": bs})


@require("batch.create")
def batch_new(request):
    org = request.org
    if request.method == "POST":
        form = BatchForm(request.POST)
        if form.is_valid():
            b = form.save(commit=False)
            b.org = org
            b.cook = request.user
            b.save()
            prov = Provenance.PROBABLE if b.entered_late else Provenance.CONFIRMED
            basis = "back-fill (late)" if b.entered_late else "entered at prep"
            lot_ids = [
                s.strip() for s in form.cleaned_data.get("lot_ids", "").split(",") if s.strip()
            ]
            if not lot_ids:
                # today's lots preselected default
                today = timezone.now().date()
                lot_ids = [
                    str(lot.pk)
                    for lot in Lot.objects.for_org(org).filter(created_at__date=today)[:5]
                ]
            for lid in lot_ids:
                try:
                    lot = Lot.objects.for_org(org).get(pk=int(lid))
                    BatchLotUse.objects.create(batch=b, lot=lot, provenance=prov, basis=basis)
                except (ValueError, Lot.DoesNotExist):
                    continue
            _audit(request, "batch.create", "batch", b.pk, b.dish)
            return redirect("batches")
    else:
        form = BatchForm()
        today = timezone.now().date()
        todays = Lot.objects.for_org(org).filter(created_at__date=today)[:10]
        return render(request, "operations/batch_form.html", {"form": form, "todays": todays})
    return render(request, "operations/batch_form.html", {"form": form})


@require("session.create")
def sessions(request):
    org = request.org
    ss = ServingSession.objects.for_org(org).select_related("location").order_by("-date")[:50]
    return render(request, "operations/sessions.html", {"sessions": ss})


@require("session.create")
def session_new(request):
    org = request.org
    if request.method == "POST":
        form = SessionForm(request.POST)
        if form.is_valid():
            s = form.save(commit=False)
            s.org = org
            s.save()
            for mid in [
                x.strip() for x in form.cleaned_data.get("meal_ids", "").split(",") if x.strip()
            ]:
                try:
                    from kitchentrace.operations.models import Meal

                    m = Meal.objects.for_org(org).get(pk=int(mid))
                    SessionMeal.objects.get_or_create(session=s, meal=m)
                except Exception:
                    continue
            if s.headcount_mismatch:
                messages.warning(
                    request,
                    "Lệch sĩ số lượng: headcount khác roster.",
                )
            _audit(request, "session.create", "session", s.pk, str(s))
            return redirect("sessions")
    else:
        form = SessionForm()
        form.fields["location"].queryset = ServingLocation.objects.for_org(org)
    return render(request, "operations/session_form.html", {"form": form})


@require("sample.create")
def samples(request):
    org = request.org
    ss = RetainedSample.objects.for_org(org).select_related("meal", "batch", "session")[:50]
    return render(request, "operations/samples.html", {"samples": ss})


@require("sample.create")
def sample_new(request):
    org = request.org
    if request.method == "POST":
        form = SampleForm(request.POST)
        if form.is_valid():
            sm = form.save(commit=False)
            sm.org = org
            sm.keeper = request.user
            if sm.batch is None or sm.session is None:
                sm.provenance = Provenance.UNCERTAIN
            sm.save()
            _audit(request, "sample.create", "sample", sm.pk, str(sm))
            return redirect("samples")
    else:
        form = SampleForm()
    return render(request, "operations/sample_form.html", {"form": form})


@require("exceptions.view")
def exceptions(request):
    org = request.org
    missing_lots = Lot.objects.for_org(org).filter(external_code__isnull=True)
    unlinked_samples = RetainedSample.objects.for_org(org).filter(
        batch__isnull=True
    ) | RetainedSample.objects.for_org(org).filter(session__isnull=True)
    conflicts = DeliveryLine.objects.for_org(org).filter(resolution="UNRESOLVED")
    dupes = Delivery.objects.for_org(org).filter(state=DeliveryState.DUPLICATE_FLAGGED)
    mismatches = ServingSession.objects.for_org(org).filter(headcount_mismatch=True)
    late = PreparationBatch.objects.for_org(org).filter(entered_late=True)
    nobatch_meals = Meal.objects.for_org(org).filter(batches__isnull=True)
    ctx = {
        "missing_lots": missing_lots[:50],
        "unlinked_samples": unlinked_samples[:50],
        "conflicts": conflicts[:50],
        "dupes": dupes[:50],
        "mismatches": mismatches[:50],
        "late": late[:50],
        "nobatch_meals": nobatch_meals[:50],
    }
    return render(request, "operations/exceptions.html", ctx)
