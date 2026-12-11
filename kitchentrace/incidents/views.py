import logging

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from kitchentrace.accounts.decorators import require
from kitchentrace.core.enums import Audience, EvidenceKind, HoldState, IncidentState
from kitchentrace.evidence.models import AuditEntry, EvidenceItem
from kitchentrace.incidents.forms import HoldForm, IncidentReportForm
from kitchentrace.incidents.models import HoldAction, Incident, Notification
from kitchentrace.incidents.transitions import TransitionError, apply_transition, check_notify
from kitchentrace.lineage.engine import backward_trace, forward_trace
from kitchentrace.lineage.provenance import GAP_STATES, UNKNOWN_STATES
from kitchentrace.operations.models import ServingSession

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
    for h in HoldAction.objects.for_org(request.org).open():
        if h.maybe_escalate():
            _audit(request, "hold.escalated", h.pk, "overdue -> ESCALATED", incident=h.incident)
    return render(
        request,
        "incidents/list.html",
        {"incidents": incs},
    )


@require("incident.create")
def incident_new(request):
    form = IncidentReportForm(request.POST or None, org=request.org)
    if request.method == "POST" and form.is_valid():
        form.instance.reported_by = request.user
        inc = form.save()
        _audit(request, "incident.create", inc.pk, inc.title, incident=inc)
        return redirect("incident_detail", pk=inc.pk)
    return render(request, "incidents/new.html", {"form": form})


@require("trace.view")
def incident_detail(request, pk):
    inc = get_object_or_404(Incident, pk=pk, org=request.org)
    lots = list(inc.suspect_lots.all())
    hops = [hop for lot in lots for hop in forward_trace(lot.pk)]
    sids = {h["node"][1] for h in hops if h["node"][0] == "session"}
    people = sum(
        s.headcount for s in ServingSession.objects.for_org(request.org).filter(pk__in=sids)
    )
    scope = {
        "lots": len(lots),
        "batches": len({h["node"][1] for h in hops if h["node"][0] == "batch"}),
        "meals": len({h["node"][1] for h in hops if h["node"][0] == "meal"}),
        "sessions": len(sids),
        "people": people,
        "gaps": sum(1 for h in hops if h["provenance"] in GAP_STATES),
    }
    unknowns = [h for h in hops if h["provenance"] in UNKNOWN_STATES][:8]
    open_holds = inc.holds.open().count()
    return render(
        request,
        "incidents/detail.html",
        {
            "inc": inc,
            "suspect_lots": lots,
            "common_sessions": list(inc.common_sessions.all()),
            "common_meals": list(inc.common_meals.all()),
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
            "common_meals_note",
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
                kind=EvidenceKind.LAB,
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
    hops = [hop for lot in inc.suspect_lots.all() for hop in forward_trace(lot.pk)]
    scope = {
        "sessions": sorted({h["node"][1] for h in hops if h["node"][0] == "session"}),
        "hop_count": len(hops),
        "has_gaps": any(h["provenance"] in GAP_STATES for h in hops),
    }
    back = [
        hop
        for session in inc.common_sessions.all()
        for hop in backward_trace(session_id=session.pk)
    ]
    fwd_gaps = sum(1 for h in hops if h["provenance"] in GAP_STATES)
    fwd_sessions = len({h["node"][1] for h in hops if h["node"][0] == "session"})
    back_gaps = sum(1 for h in back if h["provenance"] in GAP_STATES)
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
    form = HoldForm(request.POST or None, org=request.org, instance=HoldAction(incident=inc))
    if request.method == "POST" and form.is_valid():
        h = form.save()
        _audit(request, "hold.create", h.pk, h.scope_label or h.scope_kind, incident=inc)
        return redirect("incident_holds", pk=pk)
    return render(request, "incidents/hold_new.html", {"inc": inc, "form": form})


@require("trace.view")
def incident_holds(request, pk):
    inc = get_object_or_404(Incident, pk=pk, org=request.org)
    for h in inc.holds.open():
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
        h.state = HoldState.CONFIRMED
        h.confirmed_by = request.user
        h.confirmed_at = timezone.now()
        h.save()
        _audit(request, "hold.confirmed", h.pk, note[:200], incident=inc)
        messages.success(request, "Hold đã CONFIRMED.")
    return redirect("incident_holds", pk=pk)


NOTIF_TEMPLATES = {
    (Audience.INTERNAL, IncidentState.REPORTED): (
        "[Nội bộ] Ghi nhận nghi ngờ]",
        "Mô tả sự việc, số ca, bữa ăn chung.",
    ),
    (Audience.SITE, IncidentState.CONTAINED): (
        "[Site] Giữ hàng tạm thời]",
        "Danh sách món/lô bị giữ + hạn xử lý.",
    ),
    (Audience.SUPPLIER, IncidentState.CONTAINED): (
        "[NCC] Yêu cầu giữ lô]",
        "Mã lô, hóa đơn, yêu cầu xác nhận.",
    ),
    (Audience.AUTHORITY, IncidentState.CONTAINED): (
        "[Báo cáo] Nghi ngờf ATTP]",
        "Số ca, bữa ăn, mẫu lưu, phạm vi.",
    ),
    (Audience.GROUP_REPS, IncidentState.CONTAINED): (
        "[Đại diện] Thông báo]",
        "Bữa ăn liên quan, hướng dẫn theo dõi.",
    ),
}


@require("notify.send")
def incident_notify(request, pk):
    inc = get_object_or_404(Incident, pk=pk, org=request.org)
    if request.method == "POST":
        audience = request.POST.get("audience", Audience.INTERNAL)
        try:
            check_notify(inc, audience)
        except TransitionError as e:
            messages.error(request, str(e))
            return redirect("incident_detail", pk=pk)
        subj, body = NOTIF_TEMPLATES.get(
            (audience, inc.state),
            (request.POST.get("subject", "Thông báo"), request.POST.get("body", "")),
        )
        simulated = audience in (
            Audience.SUPPLIER,
            Audience.AUTHORITY,
        )  # SIMULATED external endpoint for demo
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
