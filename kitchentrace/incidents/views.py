import logging

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from kitchentrace.accounts.decorators import require
from kitchentrace.evidence.models import AuditEntry, EvidenceItem
from kitchentrace.incidents.models import HoldAction, Incident, IncidentTask, Notification
from kitchentrace.incidents.transitions import TransitionError, apply_transition, check_notify

log = logging.getLogger(__name__)


def _audit(request, action, oid, detail="", incident=None):
    AuditEntry.objects.create(
        org=request.org,
        actor=request.user,
        action=action,
        object_type="incident",
        object_id=str(oid),
        detail=detail,
        incident=incident,
    )


@require("trace.view")
def incident_list(request):
    incs = Incident.objects.for_org(request.org).order_by("-reported_at")
    # on-view evaluation: escalate overdue holds (no broker)
    for h in HoldAction.objects.for_org(request.org).exclude(state__in=("CONFIRMED", "RESOLVED")):
        if h.maybe_escalate():
            _audit(request, "hold.escalated", h.pk, "overdue -> ESCALATED", incident=h.incident)
    return render(
        request,
        "incidents/list.html",
        {
            "incidents": incs,
            "tasks": IncidentTask.objects.for_org(request.org).filter(
                assignee=request.user, state__in=["PENDING", "ASSIGNED", "IN_PROGRESS"]
            )[:20],
        },
    )


@require("incident.create")
def incident_new(request):
    if request.method == "POST":
        inc = Incident.objects.create(
            org=request.org,
            title=request.POST.get("title", "Sự cố")[:300],
            reported_by=request.user,
            case_count=int(request.POST.get("case_count", "1") or 1),
            common_meals=request.POST.get("common_meals", ""),
            common_sessions=request.POST.get("common_sessions", ""),
            sample_status=request.POST.get("sample_status", ""),
            suspect_lot_id=(
                int(request.POST["suspect_lot_id"]) if request.POST.get("suspect_lot_id") else None
            ),
        )
        _audit(request, "incident.create", inc.pk, inc.title, incident=inc)
        return redirect("incident_detail", pk=inc.pk)
    return render(request, "incidents/new.html", {})


@require("trace.view")
def incident_detail(request, pk):
    inc = get_object_or_404(Incident, pk=pk, org=request.org)
    scope = {"batches": 0, "meals": 0, "sessions": 0, "people": 0, "gaps": 0}
    unknowns = []
    if inc.suspect_lot_id:
        from kitchentrace.lineage.engine import forward_trace

        try:
            hops = forward_trace(inc.suspect_lot_id)
        except Exception:
            hops = []
        bids = {h["node"][1] for h in hops if h["node"][0] == "batch"}
        mids = {h["node"][1] for h in hops if h["node"][0] == "meal"}
        sids = {h["node"][1] for h in hops if h["node"][0] == "session"}
        from kitchentrace.operations.models import ServingSession

        people = sum(s.headcount for s in ServingSession.objects.filter(pk__in=sids))
        scope = {
            "batches": len(bids),
            "meals": len(mids),
            "sessions": len(sids),
            "people": people,
            "gaps": sum(
                1 for h in hops if h["provenance"] in ("MISSING", "UNCERTAIN", "CONFLICTING")
            ),
        }
        unknowns = [h for h in hops if h["provenance"] in ("MISSING", "CONFLICTING")][:8]
    open_holds = inc.holds.exclude(state__in=("CONFIRMED", "RESOLVED")).count()
    return render(
        request,
        "incidents/detail.html",
        {
            "inc": inc,
            "holds": inc.holds.all()[:50],
            "notifs": inc.notifications.all()[:50],
            "evidence": inc.evidence_items.all()[:50],
            "audit": inc.audit_entries.all()[:100],
            "scope": scope,
            "unknowns": unknowns,
            "open_holds": open_holds,
        },
    )


@require("incident.transition")
def incident_transition(request, pk):
    inc = get_object_or_404(Incident, pk=pk, org=request.org)
    if request.method == "POST":
        to_state = request.POST.get("to_state", "")
        # stash extra fields used by guards
        for f in (
            "cause",
            "corrective_list",
            "false_alarm_reason",
            "case_count",
            "common_meals",
            "common_sessions",
            "sample_status",
        ):
            if f in request.POST:
                v = request.POST[f]
                if f == "case_count":
                    try:
                        setattr(inc, f, int(v or 1))
                    except ValueError:
                        pass
                else:
                    setattr(inc, f, v)
        # lab doc: if lab_note provided, create EvidenceItem kind LAB
        if request.POST.get("lab_note"):
            EvidenceItem.objects.create(
                org=request.org,
                source="lab",
                uploader=request.user,
                kind="LAB",
                incident=inc,
                note=request.POST["lab_note"],
            )
        inc.save()
        try:
            apply_transition(inc, to_state, actor=request.user)
            messages.success(request, f"Chuyển {to_state} thành công.")
        except TransitionError as e:
            messages.error(request, f"Chuyển trạng thái bị chặn: {e}")
        return redirect("incident_detail", pk=pk)
    return render(request, "incidents/transition.html", {"inc": inc})


@require("trace.view")
def incident_trace(request, pk):
    inc = get_object_or_404(Incident, pk=pk, org=request.org)
    hops = []
    scope = {}
    if inc.suspect_lot_id:
        from kitchentrace.lineage.engine import exposure_scope, forward_trace

        try:
            hops = forward_trace(inc.suspect_lot_id)
            scope = exposure_scope(inc.suspect_lot_id)
        except Exception as e:
            messages.error(request, f"Trace failed: {e}")
    # common sessions backward
    back = []
    if inc.common_sessions:
        from kitchentrace.lineage.engine import backward_trace

        for tok in inc.common_sessions.split(","):
            tok = tok.strip()
            if tok.isdigit():
                try:
                    from kitchentrace.operations.models import ServingSession

                    s = ServingSession.objects.for_org(request.org).get(pk=int(tok))
                    back.extend(backward_trace(session_id=s.pk))
                except Exception:
                    continue
    fwd_gaps = sum(1 for h in hops if h["provenance"] in ("MISSING", "UNCERTAIN", "CONFLICTING"))
    fwd_sessions = len({h["node"][1] for h in hops if h["node"][0] == "session"})
    back_gaps = sum(1 for h in back if h["provenance"] in ("MISSING", "UNCERTAIN", "CONFLICTING"))
    return render(
        request,
        "incidents/trace.html",
        {
            "inc": inc,
            "hops": hops,
            "scope": scope,
            "back": back,
            "fwd_hops": len(hops),
            "fwd_gaps": fwd_gaps,
            "fwd_sessions": fwd_sessions,
            "back_gaps": back_gaps,
        },
    )


@require("hold.manage")
def hold_new(request, pk):
    inc = get_object_or_404(Incident, pk=pk, org=request.org)
    if request.method == "POST":
        from kitchentrace.operations.models import Lot

        lot = None
        if request.POST.get("scope_lot"):
            try:
                lot = Lot.objects.for_org(request.org).get(pk=int(request.POST["scope_lot"]))
            except Exception:
                lot = None
        deadline = request.POST.get("deadline") or None
        h = HoldAction.objects.create(
            org=request.org,
            incident=inc,
            scope_type=request.POST.get("scope_type", "LOT"),
            scope_lot=lot,
            scope_text=request.POST.get("scope_text", "")[:300],
            deadline=deadline if deadline else None,
            state="ASSIGNED" if request.POST.get("assignee") else "PENDING",
        )
        _audit(request, "hold.create", h.pk, h.scope_text or h.scope_type, incident=inc)
        return redirect("incident_holds", pk=pk)
    from kitchentrace.operations.models import Lot

    lots = Lot.objects.for_org(request.org)[:100]
    return render(request, "incidents/hold_new.html", {"inc": inc, "lots": lots})


@require("trace.view")
def incident_holds(request, pk):
    inc = get_object_or_404(Incident, pk=pk, org=request.org)
    for h in inc.holds.exclude(state__in=("CONFIRMED", "RESOLVED")):
        if h.maybe_escalate():
            _audit(request, "hold.escalated", h.pk, "overdue", incident=inc)
    return render(request, "incidents/holds.html", {"inc": inc, "holds": inc.holds.all()})


@require("hold.confirm")
def hold_confirm(request, pk, hid):
    inc = get_object_or_404(Incident, pk=pk, org=request.org)
    h = get_object_or_404(HoldAction, pk=hid, incident=inc)
    if request.method == "POST":
        note = request.POST.get("evidence_note", "")
        has_file = bool(request.FILES.get("evidence"))
        if not (has_file or note):
            messages.error(request, "CONFIRMED cần ảnh hoặc xác nhận (photo/ack).")
            return redirect("incident_holds", pk=pk)
        if has_file:
            h.evidence = request.FILES["evidence"]
        h.evidence_note = note
        h.state = "CONFIRMED"
        h.save()
        _audit(request, "hold.confirmed", h.pk, note[:200], incident=inc)
        messages.success(request, "Hold đã CONFIRMED.")
    return redirect("incident_holds", pk=pk)


NOTIF_TEMPLATES = {
    ("INTERNAL", "REPORTED"): (
        "[Nội bộ] Ghi nhận nghi ngờ]",
        "Mô tả sự việc, số ca, bữa ăn chung.",
    ),
    ("SITE", "CONTAINED"): (
        "[Site] Giữ hàng tạm thời]",
        "Danh sách món/lô bị giữ + hạn xử lý.",
    ),
    ("SUPPLIER", "CONTAINED"): (
        "[NCC] Yêu cầu giữ lô]",
        "Mã lô, hóa đơn, yêu cầu xác nhận.",
    ),
    ("AUTHORITY", "CONTAINED"): (
        "[Báo cáo] Nghi ngờf ATTP]",
        "Số ca, bữa ăn, mẫu lưu, phạm vi.",
    ),
    ("GROUP_REPS", "CONTAINED"): (
        "[Đại diện] Thông báo]",
        "Bữa ăn liên quan, hướng dẫn theo dõi.",
    ),
}


@require("notify.send")
def incident_notify(request, pk):
    inc = get_object_or_404(Incident, pk=pk, org=request.org)
    if request.method == "POST":
        audience = request.POST.get("audience", "INTERNAL")
        try:
            check_notify(inc, audience)
        except TransitionError as e:
            messages.error(request, str(e))
            return redirect("incident_detail", pk=pk)
        subj, body = NOTIF_TEMPLATES.get(
            (audience, inc.state),
            (request.POST.get("subject", "Thông báo"), request.POST.get("body", "")),
        )
        simulated = audience in ("SUPPLIER", "AUTHORITY")  # SIMULATED external endpoint for demo
        Notification.objects.create(
            org=request.org,
            incident=inc,
            audience=audience,
            subject=request.POST.get("subject") or subj,
            body=request.POST.get("body") or body,
            why=request.POST.get("why", ""),
            what_next=request.POST.get("what_next", ""),
            by_when=request.POST.get("by_when", ""),
            evidence_ref=request.POST.get("evidence_ref", ""),
            state_at_send=inc.state,
            sent_by=request.user,
            simulated_external=simulated,
        )
        _audit(
            request,
            f"notify.{audience}",
            inc.pk,
            f"sent at {inc.state}" + (" (SIMULATED external)" if simulated else ""),
            incident=inc,
        )
        messages.success(
            request,
            f"Đã gửi {audience}."
            + (" (SIMULATED external endpoint — demo only)" if simulated else ""),
        )
        return redirect("incident_detail", pk=pk)
    return render(request, "incidents/notify.html", {"inc": inc})
