import csv

from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from kitchentrace.accounts.decorators import require
from kitchentrace.core.enums import EvidenceKind
from kitchentrace.evidence.models import AuditEntry, EvidenceItem
from kitchentrace.incidents.models import Incident
from kitchentrace.lineage.engine import forward_trace
from kitchentrace.lineage.provenance import GAP_STATES


@require("evidence.view")
def evidence_list(request):
    items = (
        EvidenceItem.objects.for_org(request.org)
        .select_related("incident")
        .order_by("-timestamp")[:100]
    )
    return render(request, "evidence/list.html", {"items": items})


@require("evidence.create")
def evidence_new(request):
    if request.method == "POST":
        kind = request.POST.get("kind", EvidenceKind.NOTE)
        inc = None
        if request.POST.get("incident"):
            try:
                inc = Incident.objects.for_org(request.org).get(pk=int(request.POST["incident"]))
            except Exception:
                inc = None
        EvidenceItem.objects.create(
            org=request.org,
            source=request.POST.get("source", ""),
            uploader=request.user,
            kind=kind,
            incident=inc,
            note=request.POST.get("note", ""),
            file=request.FILES.get("file"),
        )
        AuditEntry.objects.create(
            org=request.org,
            actor=request.user,
            action="evidence.create",
            object_type="evidence",
            object_id=kind,
            detail=request.POST.get("note", "")[:200],
            incident=inc,
        )
        return redirect("evidence_list")
    incs = Incident.objects.for_org(request.org)[:50]
    return render(request, "evidence/new.html", {"incidents": incs})


@require("report.view")
def dossier(request, pk):
    inc = get_object_or_404(Incident, pk=pk, org=request.org)
    suspect_lots = list(inc.suspect_lots.all())
    hops = [hop for lot in suspect_lots for hop in forward_trace(lot.pk)]
    unresolved = [h for h in hops if h["provenance"] in GAP_STATES]
    sessions = sorted({h["node"][2] for h in hops if h["node"][0] == "session"})
    hold_states = {}
    for h in inc.holds.all():
        hold_states[h.state] = hold_states.get(h.state, 0) + 1
    ctx = {
        "inc": inc,
        "suspect_lots": suspect_lots,
        "common_sessions": list(inc.common_sessions.all()),
        "common_meals": list(inc.common_meals.all()),
        "holds": inc.holds.all(),
        "notifs": inc.notifications.all(),
        "evidence": inc.evidence_items.all(),
        "audit": inc.audit_entries.all(),
        "hops": hops,
        "unresolved": unresolved,
        "sessions": sessions,
        "hold_states": hold_states,
    }
    if request.GET.get("format") == "csv":
        resp = HttpResponse(content_type="text/csv")
        resp["Content-Disposition"] = f"attachment; filename=trace-{inc.pk}.csv"
        w = csv.writer(resp)
        w.writerow(["hop_type", "id", "label", "provenance", "basis"])
        for h in hops:
            t, i, label = h["node"]
            w.writerow([t, i, label, h["provenance"], h["basis"]])
        return resp
    return render(request, "evidence/dossier.html", ctx)


@require("report.view")
def audit_list(request):
    entries = AuditEntry.objects.for_org(request.org).order_by("timestamp")[:200]
    return render(request, "evidence/audit.html", {"entries": entries})
