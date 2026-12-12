from collections import Counter
from collections.abc import Sequence
from typing import Any

from django.contrib import messages
from django.db.models import Prefetch, QuerySet
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.http.response import HttpResponseBase
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic import FormView, ListView, TemplateView, View
from django.views.generic.base import ContextMixin

from kitchentrace.core.enums import Audience, HoldState, IncidentState
from kitchentrace.core.errors import DomainError, NotificationBlocked, TransitionBlocked
from kitchentrace.core.policy import Permission
from kitchentrace.core.views import OrgFormMixin, PolicyRequiredMixin, private_file_response
from kitchentrace.incidents.forms import (
    HoldBulkForm,
    HoldConfirmForm,
    HoldForm,
    HoldReleaseForm,
    IncidentReportForm,
    NotificationForm,
    TransitionForm,
)
from kitchentrace.incidents.guards import with_guard_facts
from kitchentrace.incidents.models import HoldAction, Incident
from kitchentrace.incidents.presenters import NextStep, Stepper
from kitchentrace.incidents.services import HoldService, IncidentService, NotificationService
from kitchentrace.incidents.workflow import IncidentWorkflow
from kitchentrace.lineage.graph import NodeKind
from kitchentrace.lineage.presenters import HopTable
from kitchentrace.lineage.provenance import UNKNOWN_STATES
from kitchentrace.lineage.service import TraceResult, TraceService
from kitchentrace.operations.queries import lot_options


class IncidentMixin(PolicyRequiredMixin, ContextMixin):
    """Loads the incident of the URL from the organization of the user."""

    kwargs: dict[str, Any]  # set by `View.setup`

    def incident_queryset(self) -> QuerySet[Incident]:
        return Incident.objects.for_org(self.org)

    @property
    def incident(self) -> Incident:
        if not hasattr(self, "_incident"):
            self._incident = get_object_or_404(self.incident_queryset(), pk=self.kwargs["pk"])
        return self._incident

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        return {**super().get_context_data(**kwargs), "inc": self.incident}


class IncidentListView(PolicyRequiredMixin, ListView):
    permission = Permission.INCIDENT_VIEW
    template_name = "incidents/list.html"
    context_object_name = "incidents"
    paginate_by = 50

    def get_queryset(self) -> QuerySet[Any]:
        return Incident.objects.for_org(self.org).order_by("-reported_at")


class IncidentCreateView(PolicyRequiredMixin, OrgFormMixin, FormView):
    permission = Permission.INCIDENT_CREATE
    form_class = IncidentReportForm
    template_name = "incidents/new.html"

    def get_initial(self) -> dict[str, Any]:
        """The choices that a search or a change of day sends back, so the lists keep them."""
        get = self.request.GET
        initial: dict[str, Any] = {
            name: get.getlist(name)
            for name in ("suspect_lots", "common_sessions", "common_meals")
            if get.getlist(name)
        }
        if get.get("session_date"):
            initial["session_date"] = get["session_date"]
        return initial

    def form_valid(self, form: Any) -> HttpResponse:
        data = form.cleaned_data
        incident = IncidentService(org=self.org, actor=self.actor).report(
            title=data["title"],
            case_count=data["case_count"],
            suspect_lots=list(data["suspect_lots"]),
            common_sessions=list(data["common_sessions"]),
            common_meals=list(data["common_meals"]),
            common_meals_note=data["common_meals_note"],
            sample_status=data["sample_status"],
        )
        return HttpResponseRedirect(reverse("incident_detail", kwargs={"pk": incident.pk}))


class IncidentLotOptionsView(PolicyRequiredMixin, View):
    """The list of lots for the search field of the report form."""

    permission = Permission.INCIDENT_CREATE

    def get(self, request: HttpRequest) -> HttpResponse:
        selected = [value for value in request.GET.getlist("suspect_lots") if value.isdigit()]
        lots = lot_options(
            self.org, q=request.GET.get("q", "")[:100], selected=selected, allow_held=True
        )
        return render(request, "incidents/_lot_options.html", {"lots": lots})


class IncidentDetailView(IncidentMixin, TemplateView):
    permission = Permission.INCIDENT_VIEW
    template_name = "incidents/detail.html"

    def incident_queryset(self) -> QuerySet[Incident]:
        holds = HoldAction.objects.select_related(
            "scope_lot", "scope_batch", "scope_meal", "assignee"
        ).order_by("pk")
        return (
            with_guard_facts(super().incident_queryset())
            .select_related("reported_by")
            .prefetch_related("suspect_lots", "notifications", Prefetch("holds", queryset=holds))
        )

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        inc = self.incident
        lots = list(inc.suspect_lots.all())
        result = TraceService(self.org).forward(lots)
        table = HopTable(result)
        rows = table.rows()
        exposure = result.exposure
        unknowns = [h for h in rows if h.provenance in UNKNOWN_STATES]
        holds = list(inc.holds.all())
        covered = [h for h in holds if h.state in (*HoldState.OPEN, HoldState.CONFIRMED)]
        held_lots = {h.scope_lot_id for h in covered}
        held_batches = {h.scope_batch_id for h in covered}
        pending = len([lot for lot in lots if lot.pk not in held_lots]) + len(
            set(exposure.batch_ids) - held_batches
        )
        counts = Counter(h.state for h in holds)
        step = NextStep(inc, self.role)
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
            "steps": Stepper(inc).steps(),
            "next_step": step,
            "next_targets": step.targets(),
            "suspect_lots": lots,
            "holds": holds,
            "hold_counts": [(s, counts[s.value]) for s in HoldState if counts[s.value]],
            "overdue_holds": [h for h in holds if h.is_overdue],
            "open_holds": sum(counts[s.value] for s in HoldState.OPEN),
            "pending_scope": pending,
            "notifs": list(inc.notifications.all()[:50]),
            "evidence": list(inc.evidence_items.all()[:50]),
            "audit": list(inc.audit_entries.all()[:100]),
            "scope": scope,
            "unknowns": unknowns[:8],
        }


class IncidentTransitionView(IncidentMixin, FormView):
    permission = Permission.INCIDENT_TRANSITION
    form_class = TransitionForm
    template_name = "incidents/transition.html"

    FOCUS_FIELDS = ("cause", "corrective_list", "false_alarm_reason")

    def get_initial(self) -> dict[str, Any]:
        inc = self.incident
        initial = {
            "cause": inc.cause,
            "corrective_list": inc.corrective_list,
            "false_alarm_reason": inc.false_alarm_reason,
        }
        target = self.request.GET.get("to")
        if target in IncidentState.values:
            initial["to_state"] = target
        return initial

    def get_form(self, form_class: Any = None) -> Any:
        form = super().get_form(form_class)
        form.fields["to_state"].choices = [
            (s.target.value, s.target.label) for s in IncidentWorkflow(self.incident).available()
        ]
        focus = self.request.GET.get("focus")
        if focus in self.FOCUS_FIELDS:
            form.fields[focus].widget.attrs["autofocus"] = True
        return form

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        return {
            **super().get_context_data(**kwargs),
            "steps": IncidentWorkflow(self.incident).available(),
        }

    def form_valid(self, form: Any) -> HttpResponse:
        inc = self.incident
        data = form.cleaned_data
        try:
            IncidentService(org=self.org, actor=self.actor).transition(
                inc,
                IncidentState(data["to_state"]),
                cause=data["cause"] or None,
                corrective_list=data["corrective_list"] or None,
                false_alarm_reason=data["false_alarm_reason"] or None,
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

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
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

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        return {
            **super().get_context_data(**kwargs),
            "holds": self.incident.holds.select_related(
                "scope_lot", "scope_batch", "scope_meal", "assignee"
            ).order_by("pk"),
            "confirm_form": HoldConfirmForm(auto_id=False),
            "release_form": HoldReleaseForm(auto_id=False),
        }


class HoldFileView(IncidentMixin, View):
    permission = Permission.INCIDENT_VIEW

    def get(self, request: HttpRequest, pk: int, hid: int) -> HttpResponseBase:
        hold = get_object_or_404(self.incident.holds, pk=hid)
        return private_file_response(hold.evidence_file)


class HoldCreateView(IncidentMixin, OrgFormMixin, FormView):
    permission = Permission.HOLD_MANAGE
    form_class = HoldForm
    template_name = "incidents/hold_new.html"

    def get_form_kwargs(self) -> dict[str, Any]:
        return {**super().get_form_kwargs(), "instance": HoldAction(incident=self.incident)}

    def form_valid(self, form: Any) -> HttpResponse:
        data = form.cleaned_data
        HoldService(org=self.org, actor=self.actor).place(
            self.incident,
            scope_lot=data["scope_lot"],
            scope_batch=data["scope_batch"],
            scope_meal=data["scope_meal"],
            scope_note=data["scope_note"],
            assignee=data["assignee"],
            deadline=data["deadline"],
        )
        return HttpResponseRedirect(reverse("incident_holds", kwargs={"pk": self.incident.pk}))


class HoldBulkCreateView(IncidentMixin, OrgFormMixin, FormView):
    """Lists the holds of the whole scope before the user sends one form for all of them."""

    permission = Permission.HOLD_MANAGE
    form_class = HoldBulkForm
    template_name = "incidents/hold_bulk.html"

    def scope_result(self) -> TraceResult:
        if not hasattr(self, "_result"):
            lots = list(self.incident.suspect_lots.all())
            self._result = TraceService(self.org).forward(lots)
        return self._result

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        lots, batches = HoldService(org=self.org, actor=self.actor).scope_to_hold(
            self.incident, self.scope_result()
        )
        return {
            **super().get_context_data(**kwargs),
            "lots": lots,
            "batches": batches,
            "total": len(lots) + len(batches),
        }

    def form_valid(self, form: Any) -> HttpResponse:
        holds = HoldService(org=self.org, actor=self.actor).place_for_scope(
            self.incident,
            self.scope_result(),
            assignee=form.cleaned_data["assignee"],
            deadline=form.cleaned_data["deadline"],
        )
        messages.success(self.request, _("Đã đặt %(count)d lệnh giữ.") % {"count": len(holds)})
        return HttpResponseRedirect(reverse("incident_detail", kwargs={"pk": self.incident.pk}))


class HoldPostMixin(IncidentMixin):
    """A POST-only view of one hold that sends the user back to the hold list."""

    http_method_names: Sequence[str] = ["post"]

    def get_success_url(self) -> str:
        return reverse("incident_holds", kwargs={"pk": self.incident.pk})

    def form_invalid(self, form: Any) -> HttpResponse:
        for errors in form.errors.values():
            for error in errors:
                messages.error(self.request, error)
        return HttpResponseRedirect(self.get_success_url())

    def hold(self) -> HoldAction:
        return get_object_or_404(self.incident.holds, pk=self.kwargs["hid"])


class HoldConfirmView(HoldPostMixin, FormView):
    permission = Permission.HOLD_CONFIRM
    form_class = HoldConfirmForm

    def form_valid(self, form: Any) -> HttpResponse:
        try:
            HoldService(org=self.org, actor=self.actor).confirm(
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

    def form_valid(self, form: Any) -> HttpResponse:
        try:
            HoldService(org=self.org, actor=self.actor).release(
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

    def get_form_kwargs(self) -> dict[str, Any]:
        return {**super().get_form_kwargs(), "incident": self.incident}

    def get_initial(self) -> dict[str, Any]:
        """The audience of the query string, and the subject and body that the text table gives."""
        inc = self.incident
        workflow = IncidentWorkflow(inc)
        blocked = {a for a in Audience if workflow.notify_blockers(a)}
        wanted = self.request.GET.get("audience")
        audience = Audience(wanted) if wanted in Audience.values else Audience.INTERNAL
        if audience in blocked:
            audience = Audience.INTERNAL
        subject, body = NotificationService(org=self.org, actor=self.actor).preview(inc, audience)
        return {"audience": audience, "subject": subject, "body": body}

    def form_valid(self, form: Any) -> HttpResponse:
        inc = self.incident
        data = form.cleaned_data
        try:
            notification = NotificationService(org=self.org, actor=self.actor).send(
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
