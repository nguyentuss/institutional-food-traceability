from django.shortcuts import get_object_or_404, render

from kitchentrace.accounts.decorators import require
from kitchentrace.core.enums import DeliveryState, HoldState, IncidentState
from kitchentrace.operations.models import Lot, Meal, ServingSession


def home(request):
    ctx = {"authed": request.user.is_authenticated}
    org = getattr(request, "org", None)
    if org is not None:
        from django.utils import timezone

        from kitchentrace.evidence.models import AuditEntry
        from kitchentrace.incidents.models import HoldAction, Incident
        from kitchentrace.operations.models import (
            Delivery,
            DeliveryLine,
            Lot,
            Meal,
            PreparationBatch,
            RetainedSample,
            ServingSession,
        )

        today = timezone.now().date()
        active = (
            Incident.objects.for_org(org)
            .filter(state__in=IncidentState.ACTIVE)
            .order_by("-reported_at")[:5]
        )
        overdue = [
            h
            for h in HoldAction.objects.for_org(org).filter(state__in=HoldState.OPEN)[:50]
            if h.is_overdue()
        ]
        open_holds = HoldAction.objects.for_org(org).filter(state__in=HoldState.OPEN).count()
        exc = {
            "Lô thiếu mã": Lot.objects.for_org(org).filter(external_code__isnull=True).count(),
            "Mẫu chưa liên kết": RetainedSample.objects.for_org(org)
            .filter(batch__isnull=True)
            .count()
            + RetainedSample.objects.for_org(org)
            .filter(session__isnull=True)
            .exclude(batch__isnull=True)
            .count(),
            "Xung đột số lượng": DeliveryLine.objects.for_org(org)
            .filter(resolution="UNRESOLVED")
            .count(),
            "Trùng phiếu": Delivery.objects.for_org(org)
            .filter(state=DeliveryState.DUPLICATE_FLAGGED)
            .count(),
            "Lệch headcount": ServingSession.objects.for_org(org)
            .filter(headcount_mismatch=True)
            .count(),
            "Nhập trễ": PreparationBatch.objects.for_org(org).filter(entered_late=True).count(),
            "Món chưa có mẻ": Meal.objects.for_org(org).filter(batches__isnull=True).count(),
        }
        ctx.update(
            {
                "incidents": active,
                "overdue_holds": overdue,
                "open_holds": open_holds,
                "today_deliveries": Delivery.objects.for_org(org)
                .filter(received_at__date=today)
                .count(),
                "today_batches": PreparationBatch.objects.for_org(org)
                .filter(started_at__date=today)
                .count(),
                "today_sessions": ServingSession.objects.for_org(org).filter(date=today).count(),
                "exc": exc,
                "exc_total": sum(exc.values()),
                "recent": AuditEntry.objects.for_org(org).order_by("-timestamp")[:8],
            }
        )
    return render(request, "home.html", ctx)


def forbidden_403(request, exception=None):
    role = getattr(getattr(request, "membership", None), "role", "")
    return render(request, "403.html", {"role": role}, status=403)


def not_found_404(request, exception=None):
    return render(request, "404.html", {}, status=404)


@require("trace.view")
def forward(request, lot_id):
    from kitchentrace.lineage.engine import forward_trace

    lot = get_object_or_404(Lot, pk=lot_id, org=request.org)
    hops = forward_trace(lot.pk)
    return render(request, "trace/forward.html", {"lot": lot, "hops": hops})


@require("trace.view")
def backward_session(request, session_id):
    from kitchentrace.lineage.engine import backward_trace

    s = get_object_or_404(ServingSession, pk=session_id, org=request.org)
    hops = backward_trace(session_id=s.pk)
    return render(request, "trace/backward.html", {"session": s, "hops": hops})


@require("trace.view")
def backward_meal(request, meal_id):
    from kitchentrace.lineage.engine import backward_trace

    m = get_object_or_404(Meal, pk=meal_id, org=request.org)
    hops = backward_trace(meal_id=m.pk)
    return render(request, "trace/backward.html", {"meal": m, "hops": hops})


@require("trace.view")
def explorer(request):
    """Interactive Traceability Explorer: one visual lineage, both directions."""
    from kitchentrace.lineage.tree import backward_tree, forward_tree
    from kitchentrace.operations.models import Lot, Meal, ServingSession

    org = request.org
    lot = session = meal = None
    try:
        if request.GET.get("lot"):
            lot = Lot.objects.for_org(org).get(pk=int(request.GET["lot"]))
        elif request.GET.get("session"):
            session = ServingSession.objects.for_org(org).get(pk=int(request.GET["session"]))
        elif request.GET.get("meal"):
            meal = Meal.objects.for_org(org).get(pk=int(request.GET["meal"]))
    except (ValueError, Lot.DoesNotExist, ServingSession.DoesNotExist, Meal.DoesNotExist):
        lot = session = meal = None
    if lot is None and session is None and meal is None:
        from kitchentrace.incidents.models import Incident

        inc = (
            Incident.objects.for_org(org)
            .exclude(state__in=(IncidentState.DOCUMENTED, IncidentState.FALSE_ALARM))
            .order_by("-reported_at")
            .first()
        )
        if inc and inc.suspect_lot_id:
            try:
                lot = Lot.objects.for_org(org).get(pk=inc.suspect_lot_id)
            except Lot.DoesNotExist:
                lot = None
        if lot is None:
            lot = Lot.objects.for_org(org).order_by("pk").first()
    direction = "forward"
    try:
        if lot is not None:
            tree = forward_tree(lot.pk)
        elif session is not None:
            tree = backward_tree(session_id=session.pk)
        else:
            tree = backward_tree(meal_id=meal.pk)
            direction = "backward"
        if session is not None or meal is not None:
            direction = "backward"
    except (Lot.DoesNotExist, ServingSession.DoesNotExist, Meal.DoesNotExist):
        tree = {"nodes": [], "edges": [], "width": 600, "height": 120, "root": ""}
    counts = {}
    for n in tree["nodes"]:
        counts[n["type"]] = counts.get(n["type"], 0) + 1
    gaps = sum(1 for n in tree["nodes"] if n["type"] == "gap")

    details = {
        n["key"]: {
            "title": n["label"],
            "sub": n["sub"],
            "prov": n["provenance"],
            "basis": n["basis"],
            "rows": n["detail"],
        }
        for n in tree["nodes"]
    }
    ctx = {
        "tree": tree,
        "details": details,
        "counts": counts,
        "gaps": gaps,
        "direction": direction,
        "sel_lot": lot,
        "sel_session": session,
        "sel_meal": meal,
        "lots": Lot.objects.for_org(org).order_by("pk")[:200],
        "sessions": ServingSession.objects.for_org(org).order_by("-date")[:100],
        "meals": Meal.objects.for_org(org).order_by("-date")[:100],
    }
    return render(request, "trace/explorer.html", ctx)
