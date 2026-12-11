from django.contrib import messages
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic import FormView, ListView, TemplateView, View

from kitchentrace.core.enums import IncidentState
from kitchentrace.core.errors import DomainError, NotificationBlocked, TransitionBlocked
from kitchentrace.core.policy import Permission
from kitchentrace.core.views import OrgFormMixin, PolicyRequiredMixin, private_file_response
from kitchentrace.incidents.forms import (
    HoldConfirmForm,
    HoldForm,
    HoldReleaseForm,
    IncidentReportForm,
    NotificationForm,
    TransitionForm,
)
from kitchentrace.incidents.models import HoldAction, Incident
from kitchentrace.incidents.services import HoldService, IncidentService, NotificationService
from kitchentrace.incidents.workflow import IncidentWorkflow
from kitchentrace.lineage.graph import NodeKind
from kitchentrace.lineage.presenters import HopTable
from kitchentrace.lineage.provenance import UNKNOWN_STATES
from kitchentrace.lineage.service import TraceService


class IncidentMixin(PolicyRequiredMixin):
    """Loads the incident of the URL from the organization of the user."""

    @property
    def incident(self):
        if not hasattr(self, "_incident"):
            self._incident = get_object_or_404(
                Incident.objects.for_org(self.org), pk=self.kwargs["pk"]
            )
        return self._incident

    def get_context_data(self, **kwargs):
        return {**super().get_context_data(**kwargs), "inc": self.incident}


class IncidentListView(PolicyRequiredMixin, ListView):
    permission = Permission.INCIDENT_VIEW
    template_name = "incidents/list.html"
    context_object_name = "incidents"
    paginate_by = 50

    def get_queryset(self):
        return Incident.objects.for_org(self.org).order_by("-reported_at")


class IncidentCreateView(PolicyRequiredMixin, OrgFormMixin, FormView):
    permission = Permission.INCIDENT_CREATE
    form_class = IncidentReportForm
    template_name = "incidents/new.html"

    def form_valid(self, form):
        data = form.cleaned_data
        incident = IncidentService(org=self.org, actor=self.request.user).report(
            title=data["title"],
            case_count=data["case_count"],
            suspect_lots=list(data["suspect_lots"]),
            common_sessions=list(data["common_sessions"]),
            common_meals=list(data["common_meals"]),
            common_meals_note=data["common_meals_note"],
            sample_status=data["sample_status"],
        )
        return HttpResponseRedirect(reverse("incident_detail", kwargs={"pk": incident.pk}))


class IncidentDetailView(IncidentMixin, TemplateView):
    permission = Permission.INCIDENT_VIEW
    template_name = "incidents/detail.html"

    def get_context_data(self, **kwargs):
        inc = self.incident
        lots = list(inc.suspect_lots.all())
        result = TraceService(self.org).forward(lots)
        table = HopTable(result)
        exposure = result.exposure
        scope = {
            "lots": len(lots),
            "batches": len(exposure.batch_ids),
            "meals": len(exposure.meal_ids),
            "sessions": len(exposure.session_ids),
            "people": exposure.headcount,
            "gaps": len(table.unresolved()),
        }
        return {
            **super().get_context_data(**kwargs),
            "suspect_lots": lots,
            "common_sessions": list(inc.common_sessions.all()),
            "common_meals": list(inc.common_meals.all()),
            "holds": inc.holds.all()[:50],
            "notifs": inc.notifications.all()[:50],
            "evidence": inc.evidence_items.all()[:50],
            "audit": inc.audit_entries.all()[:100],
            "scope": scope,
            "unknowns": [h for h in table.rows() if h.provenance in UNKNOWN_STATES][:8],
            "open_holds": inc.holds.open().count(),
        }


class IncidentTransitionView(IncidentMixin, FormView):
    permission = Permission.INCIDENT_TRANSITION
    form_class = TransitionForm
    template_name = "incidents/transition.html"

    def get_initial(self):
        inc = self.incident
        return {
            "cause": inc.cause,
            "corrective_list": inc.corrective_list,
            "false_alarm_reason": inc.false_alarm_reason,
        }

    def get_context_data(self, **kwargs):
        return {
            **super().get_context_data(**kwargs),
            "steps": IncidentWorkflow(self.incident).available(),
        }

    def form_valid(self, form):
        inc = self.incident
        data = form.cleaned_data
        try:
            IncidentService(org=self.org, actor=self.request.user).transition(
                inc,
                IncidentState(data["to_state"]),
                cause=data["cause"],
                corrective_list=data["corrective_list"],
                false_alarm_reason=data["false_alarm_reason"],
                lab_note=data["lab_note"],
            )
        except TransitionBlocked as blocked:
            for requirement in blocked.unmet:
                form.add_error(None, requirement.message)
            return self.form_invalid(form)
        except DomainError as error:
            form.add_error(None, str(error))
            return self.form_invalid(form)
        messages.success(
            self.request,
            _("Chuyển %(state)s thành công.") % {"state": data["to_state"]},
        )
        return HttpResponseRedirect(reverse("incident_detail", kwargs={"pk": inc.pk}))


class IncidentTraceView(IncidentMixin, TemplateView):
    permission = Permission.INCIDENT_VIEW
    template_name = "incidents/trace.html"

    def get_context_data(self, **kwargs):
        inc = self.incident
        service = TraceService(self.org)
        forward = HopTable(service.forward(list(inc.suspect_lots.all())))
        backward = HopTable(service.backward(sessions=list(inc.common_sessions.all())))
        hops = forward.rows()
        back = backward.rows()
        return {
            **super().get_context_data(**kwargs),
            "hops": hops,
            "back": back,
            "fwd_hops": len(hops),
            "fwd_gaps": len(forward.unresolved()),
            "fwd_sessions": len({h.id for h in hops if h.kind == NodeKind.SESSION}),
            "back_gaps": len(backward.unresolved()),
        }


class HoldListView(IncidentMixin, TemplateView):
    permission = Permission.INCIDENT_VIEW
    template_name = "incidents/holds.html"

    def get_context_data(self, **kwargs):
        return {
            **super().get_context_data(**kwargs),
            "holds": self.incident.holds.all(),
            "confirm_form": HoldConfirmForm(auto_id=False),
            "release_form": HoldReleaseForm(auto_id=False),
        }


class HoldFileView(IncidentMixin, View):
    permission = Permission.INCIDENT_VIEW

    def get(self, request, pk, hid):
        hold = get_object_or_404(self.incident.holds, pk=hid)
        return private_file_response(hold.evidence_file)


class HoldCreateView(IncidentMixin, OrgFormMixin, FormView):
    permission = Permission.HOLD_MANAGE
    form_class = HoldForm
    template_name = "incidents/hold_new.html"

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "instance": HoldAction(incident=self.incident)}

    def form_valid(self, form):
        data = form.cleaned_data
        HoldService(org=self.org, actor=self.request.user).place(
            self.incident,
            scope_lot=data["scope_lot"],
            scope_batch=data["scope_batch"],
            scope_meal=data["scope_meal"],
            scope_note=data["scope_note"],
            assignee=data["assignee"],
            deadline=data["deadline"],
        )
        return HttpResponseRedirect(reverse("incident_holds", kwargs={"pk": self.incident.pk}))


class HoldPostMixin(IncidentMixin):
    """A POST-only view of one hold that sends the user back to the hold list."""

    http_method_names = ["post"]

    def get_success_url(self):
        return reverse("incident_holds", kwargs={"pk": self.incident.pk})

    def form_invalid(self, form):
        for errors in form.errors.values():
            for error in errors:
                messages.error(self.request, error)
        return HttpResponseRedirect(self.get_success_url())

    def hold(self):
        return get_object_or_404(self.incident.holds, pk=self.kwargs["hid"])


class HoldConfirmView(HoldPostMixin, FormView):
    permission = Permission.HOLD_CONFIRM
    form_class = HoldConfirmForm

    def form_valid(self, form):
        try:
            HoldService(org=self.org, actor=self.request.user).confirm(
                self.hold(),
                note=form.cleaned_data["evidence_note"],
                file=form.cleaned_data["evidence"],
            )
        except DomainError as error:
            messages.error(self.request, str(error))
            return HttpResponseRedirect(self.get_success_url())
        messages.success(self.request, _("Lệnh giữ đã được xác nhận."))
        return super().form_valid(form)


class HoldReleaseView(HoldPostMixin, FormView):
    permission = Permission.HOLD_MANAGE
    form_class = HoldReleaseForm

    def form_valid(self, form):
        try:
            HoldService(org=self.org, actor=self.request.user).release(
                self.hold(), note=form.cleaned_data["note"]
            )
        except DomainError as error:
            messages.error(self.request, str(error))
            return HttpResponseRedirect(self.get_success_url())
        messages.success(self.request, _("Đã gỡ lệnh giữ."))
        return super().form_valid(form)


class NotifyView(IncidentMixin, FormView):
    permission = Permission.NOTIFY_SEND
    form_class = NotificationForm
    template_name = "incidents/notify.html"

    def form_valid(self, form):
        inc = self.incident
        data = form.cleaned_data
        try:
            notification = NotificationService(org=self.org, actor=self.request.user).send(
                inc,
                audience=data["audience"],
                subject=data["subject"],
                body=data["body"],
                why=data["why"],
                what_next=data["what_next"],
                by_when=data["by_when"],
                evidence_ref=data["evidence_ref"],
            )
        except NotificationBlocked as blocked:
            for requirement in blocked.unmet:
                form.add_error(None, requirement.message)
            return self.form_invalid(form)
        text = _("Đã gửi %(audience)s.") % {"audience": data["audience"]}
        if notification.simulated_external:
            text = _("Đã gửi %(audience)s. (Giả lập, không gửi ra ngoài)") % {
                "audience": data["audience"]
            }
        messages.success(self.request, text)
        return HttpResponseRedirect(reverse("incident_detail", kwargs={"pk": inc.pk}))
