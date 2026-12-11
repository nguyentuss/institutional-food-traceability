from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse_lazy
from django.views.generic import FormView, ListView, View

from kitchentrace.core.policy import Permission
from kitchentrace.core.views import OrgFormMixin, PolicyRequiredMixin
from kitchentrace.evidence.audit import AuditLog
from kitchentrace.evidence.forms import EvidenceForm
from kitchentrace.evidence.models import AuditEntry, EvidenceItem
from kitchentrace.incidents.models import Incident
from kitchentrace.lineage.graph import NodeKind
from kitchentrace.lineage.presenters import HopTable
from kitchentrace.lineage.service import TraceService


class EvidenceListView(PolicyRequiredMixin, ListView):
    permission = Permission.EVIDENCE_VIEW
    template_name = "evidence/list.html"
    context_object_name = "items"
    paginate_by = 50

    def get_queryset(self):
        return (
            EvidenceItem.objects.for_org(self.org).select_related("incident").order_by("-timestamp")
        )


class EvidenceCreateView(PolicyRequiredMixin, OrgFormMixin, FormView):
    permission = Permission.EVIDENCE_CREATE
    form_class = EvidenceForm
    template_name = "evidence/new.html"
    success_url = reverse_lazy("evidence_list")

    def form_valid(self, form):
        with transaction.atomic():
            item = form.save(commit=False)
            item.uploader = self.request.user
            item.save()
            AuditLog(org=self.org, actor=self.request.user).record(
                "evidence.create", item, detail=item.note[:200], incident=item.incident
            )
        return super().form_valid(form)


class DossierView(PolicyRequiredMixin, View):
    permission = Permission.REPORT_VIEW

    def get(self, request, pk):
        inc = get_object_or_404(Incident.objects.for_org(self.org), pk=pk)
        suspect_lots = list(inc.suspect_lots.all())
        result = TraceService(self.org).forward(suspect_lots)
        table = HopTable(result)
        if request.GET.get("format") == "csv":
            return self.csv_response(inc, table)
        hold_states = {}
        for hold in inc.holds.all():
            hold_states[hold.state] = hold_states.get(hold.state, 0) + 1
        context = {
            "inc": inc,
            "suspect_lots": suspect_lots,
            "common_sessions": list(inc.common_sessions.all()),
            "common_meals": list(inc.common_meals.all()),
            "holds": inc.holds.all(),
            "notifs": inc.notifications.all(),
            "evidence": inc.evidence_items.all(),
            "audit": inc.audit_entries.all(),
            "hops": table.rows(),
            "unresolved": table.unresolved(),
            "sessions": sorted(node.label for node in result.graph.nodes_of(NodeKind.SESSION)),
            "hold_states": hold_states,
        }
        return render(request, "evidence/dossier.html", context)

    @staticmethod
    def csv_response(inc, table):
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = f"attachment; filename=trace-{inc.pk}.csv"
        table.write_csv(response)
        return response


class AuditListView(PolicyRequiredMixin, ListView):
    permission = Permission.AUDIT_VIEW
    template_name = "evidence/audit.html"
    context_object_name = "entries"
    paginate_by = 100

    def get_queryset(self):
        return AuditEntry.objects.for_org(self.org).order_by("timestamp", "pk")
