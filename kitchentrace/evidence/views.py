from typing import Any

from django.db import transaction
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.http.response import HttpResponseBase
from django.shortcuts import get_object_or_404, render
from django.urls import reverse_lazy
from django.views.generic import FormView, ListView, View

from kitchentrace.core.enums import Provenance
from kitchentrace.core.policy import Permission
from kitchentrace.core.views import OrgFormMixin, PolicyRequiredMixin, private_file_response
from kitchentrace.evidence.audit import AuditLog
from kitchentrace.evidence.dossier import Dossier, DossierBuilder
from kitchentrace.evidence.forms import EvidenceForm
from kitchentrace.evidence.models import AuditEntry, EvidenceItem
from kitchentrace.incidents.models import Incident
from kitchentrace.lineage.presenters import write_hop_csv
from kitchentrace.lineage.provenance import ProvenanceMachine


class EvidenceListView(PolicyRequiredMixin, ListView):
    permission = Permission.EVIDENCE_VIEW
    template_name = "evidence/list.html"
    context_object_name = "items"
    paginate_by = 50

    def get_queryset(self) -> QuerySet[Any]:
        return (
            EvidenceItem.objects.for_org(self.org).select_related("incident").order_by("-timestamp")
        )


class EvidenceCreateView(PolicyRequiredMixin, OrgFormMixin, FormView):
    permission = Permission.EVIDENCE_CREATE
    form_class = EvidenceForm
    template_name = "evidence/new.html"
    success_url = reverse_lazy("evidence_list")

    def get_initial(self) -> dict[str, Any]:
        """A link from an incident page names the incident and the kind of the new item."""
        return {k: self.request.GET[k] for k in ("incident", "kind") if self.request.GET.get(k)}

    def form_valid(self, form: Any) -> HttpResponse:
        with transaction.atomic():
            item = form.save(commit=False)
            item.uploader = self.request.user
            item.save()
            if item.supersedes is not None:
                ProvenanceMachine.change(
                    item.supersedes,
                    Provenance.OUTDATED,
                    fields={"superseded_by": item.pk},
                    actor=self.actor,
                )
            AuditLog(org=self.org, actor=self.actor).record(
                "evidence.create", item, detail=item.note[:200], incident=item.incident
            )
        return super().form_valid(form)


class EvidenceFileView(PolicyRequiredMixin, View):
    permission = Permission.EVIDENCE_VIEW

    def get(self, request: HttpRequest, pk: int) -> HttpResponseBase:
        item = get_object_or_404(EvidenceItem.objects.for_org(self.org), pk=pk)
        return private_file_response(item.file, filename=item.file_name)


class DossierView(PolicyRequiredMixin, View):
    permission = Permission.REPORT_VIEW

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        inc = get_object_or_404(Incident.objects.for_org(self.org), pk=pk)
        dossier = DossierBuilder(inc).build()
        if request.GET.get("format") == "csv":
            return self.csv_response(inc, dossier)
        context = {
            "inc": inc,
            "dossier": dossier,
            "suspect_lots": list(inc.suspect_lots.all()),
            "common_sessions": list(inc.common_sessions.all()),
            "common_meals": list(inc.common_meals.all()),
            "holds": dossier.holds,
            "notifs": dossier.notifications,
            "evidence": dossier.evidence,
            "audit": dossier.audit,
            "hops": dossier.hop_rows,
            "unresolved": dossier.unresolved,
            "sessions": dossier.session_labels,
            "hold_states": dossier.hold_counts,
        }
        return render(request, "evidence/dossier.html", context)

    @staticmethod
    def csv_response(inc: Incident, dossier: Dossier) -> HttpResponse:
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = f"attachment; filename=trace-{inc.pk}.csv"
        response["X-Dossier-Digest"] = dossier.digest
        write_hop_csv(dossier.hop_rows, response)
        return response


class AuditListView(PolicyRequiredMixin, ListView):
    permission = Permission.AUDIT_VIEW
    template_name = "evidence/audit.html"
    context_object_name = "entries"
    paginate_by = 100

    def get_queryset(self) -> QuerySet[Any]:
        return AuditEntry.objects.for_org(self.org).order_by("timestamp", "pk")
