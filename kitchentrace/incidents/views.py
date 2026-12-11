from django.contrib import messages
from django.db import transaction
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.views.generic import FormView, ListView, TemplateView

from kitchentrace.core.enums import Audience, EvidenceKind, HoldState, IncidentState
from kitchentrace.core.policy import Permission
from kitchentrace.core.views import OrgFormMixin, PolicyRequiredMixin
from kitchentrace.evidence.audit import AuditLog
from kitchentrace.evidence.models import EvidenceItem
from kitchentrace.incidents.forms import (
    HoldConfirmForm,
    HoldForm,
    IncidentReportForm,
    NotificationForm,
    TransitionForm,
)
from kitchentrace.incidents.models import HoldAction, Incident, Notification
from kitchentrace.incidents.services import IncidentService
from kitchentrace.incidents.transitions import TransitionError, apply_transition, check_notify
from kitchentrace.lineage.engine import backward_trace, forward_trace
from kitchentrace.lineage.provenance import GAP_STATES, UNKNOWN_STATES
from kitchentrace.operations.models import ServingSession

NOTIF_TEMPLATES = {
    (Audience.INTERNAL, IncidentState.REPORTED): (
        "[Nội bộ] Ghi nhận nghi ngờ",
        "Mô tả sự việc, số ca, bữa ăn chung.",
    ),
    (Audience.SITE, IncidentState.CONTAINED): (
        "[Site] Giữ hàng tạm thời",
        "Danh sách món/lô bị giữ + hạn xử lý.",
    ),
    (Audience.SUPPLIER, IncidentState.CONTAINED): (
        "[NCC] Yêu cầu giữ lô",
        "Mã lô, hóa đơn, yêu cầu xác nhận.",
    ),
    (Audience.AUTHORITY, IncidentState.CONTAINED): (
        "[Báo cáo] Nghi ngờ ATTP",
        "Số ca, bữa ăn, mẫu lưu, phạm vi.",
    ),
    (Audience.GROUP_REPS, IncidentState.CONTAINED): (
        "[Đại diện] Thông báo",
        "Bữa ăn liên quan, hướng dẫn theo dõi.",
    ),
}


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

    def audit_log(self):
        return AuditLog(org=self.org, actor=self.request.user)

    def escalate_overdue(self, holds):
        for hold in holds.open():
            if hold.maybe_escalate():
                self.audit_log().record(
                    "hold.escalated", hold, detail="overdue -> ESCALATED", incident=hold.incident
                )


class IncidentListView(PolicyRequiredMixin, ListView):
    permission = Permission.INCIDENT_VIEW
    template_name = "incidents/list.html"
    context_object_name = "incidents"
    paginate_by = 50

    def get(self, request, *args, **kwargs):
        # On-view evaluation: escalate overdue holds. No broker is present.
        audit = AuditLog(org=self.org, actor=request.user)
        for hold in HoldAction.objects.for_org(self.org).open().select_related("incident"):
            if hold.maybe_escalate():
                audit.record(
                    "hold.escalated", hold, detail="overdue -> ESCALATED", incident=hold.incident
                )
        return super().get(request, *args, **kwargs)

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
        hops = [hop for lot in lots for hop in forward_trace(lot.pk)]
        session_ids = {h["node"][1] for h in hops if h["node"][0] == "session"}
        people = sum(
            s.headcount for s in ServingSession.objects.for_org(self.org).filter(pk__in=session_ids)
        )
        scope = {
            "lots": len(lots),
            "batches": len({h["node"][1] for h in hops if h["node"][0] == "batch"}),
            "meals": len({h["node"][1] for h in hops if h["node"][0] == "meal"}),
            "sessions": len(session_ids),
            "people": people,
            "gaps": sum(1 for h in hops if h["provenance"] in GAP_STATES),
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
            "unknowns": [h for h in hops if h["provenance"] in UNKNOWN_STATES][:8],
            "open_holds": inc.holds.open().count(),
        }


class IncidentTransitionView(IncidentMixin, FormView):
    permission = Permission.INCIDENT_TRANSITION
    form_class = TransitionForm
    template_name = "incidents/transition.html"

    def get_initial(self):
        return {"cause": self.incident.cause, "corrective_list": self.incident.corrective_list}

    def form_valid(self, form):
        inc = self.incident
        data = form.cleaned_data
        to_state = data["to_state"]
        inc.cause = data["cause"]
        inc.corrective_list = data["corrective_list"]
        inc.false_alarm_reason = data["false_alarm_reason"]
        with transaction.atomic():
            if data["lab_note"]:
                EvidenceItem.objects.create(
                    org=self.org,
                    source="lab",
                    uploader=self.request.user,
                    kind=EvidenceKind.LAB,
                    incident=inc,
                    note=data["lab_note"],
                )
            inc.save()
        try:
            apply_transition(inc, to_state, actor=self.request.user)
            messages.success(self.request, f"Chuyển {to_state} thành công.")
        except TransitionError as error:
            messages.error(self.request, f"Chuyển trạng thái bị chặn: {error}")
        return HttpResponseRedirect(reverse("incident_detail", kwargs={"pk": inc.pk}))


class IncidentTraceView(IncidentMixin, TemplateView):
    permission = Permission.INCIDENT_VIEW
    template_name = "incidents/trace.html"

    def get_context_data(self, **kwargs):
        inc = self.incident
        hops = [hop for lot in inc.suspect_lots.all() for hop in forward_trace(lot.pk)]
        back = [
            hop
            for session in inc.common_sessions.all()
            for hop in backward_trace(session_id=session.pk)
        ]
        return {
            **super().get_context_data(**kwargs),
            "hops": hops,
            "scope": {
                "sessions": sorted({h["node"][1] for h in hops if h["node"][0] == "session"}),
                "hop_count": len(hops),
                "has_gaps": any(h["provenance"] in GAP_STATES for h in hops),
            },
            "back": back,
            "fwd_hops": len(hops),
            "fwd_gaps": sum(1 for h in hops if h["provenance"] in GAP_STATES),
            "fwd_sessions": len({h["node"][1] for h in hops if h["node"][0] == "session"}),
            "back_gaps": sum(1 for h in back if h["provenance"] in GAP_STATES),
        }


class HoldListView(IncidentMixin, TemplateView):
    permission = Permission.INCIDENT_VIEW
    template_name = "incidents/holds.html"

    def get(self, request, *args, **kwargs):
        self.escalate_overdue(self.incident.holds)
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        return {
            **super().get_context_data(**kwargs),
            "holds": self.incident.holds.all(),
            "confirm_form": HoldConfirmForm(auto_id=False),
        }


class HoldCreateView(IncidentMixin, OrgFormMixin, FormView):
    permission = Permission.HOLD_MANAGE
    form_class = HoldForm
    template_name = "incidents/hold_new.html"

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "instance": HoldAction(incident=self.incident)}

    def form_valid(self, form):
        with transaction.atomic():
            hold = form.save()
            self.audit_log().record(
                "hold.create",
                hold,
                detail=hold.scope_label or str(hold.scope_kind),
                incident=self.incident,
            )
        return HttpResponseRedirect(reverse("incident_holds", kwargs={"pk": self.incident.pk}))


class HoldConfirmView(IncidentMixin, FormView):
    permission = Permission.HOLD_CONFIRM
    form_class = HoldConfirmForm
    http_method_names = ["post"]

    def get_success_url(self):
        return reverse("incident_holds", kwargs={"pk": self.incident.pk})

    def form_invalid(self, form):
        for errors in form.errors.values():
            for error in errors:
                messages.error(self.request, error)
        return HttpResponseRedirect(self.get_success_url())

    def form_valid(self, form):
        hold = get_object_or_404(self.incident.holds, pk=self.kwargs["hid"])
        note = form.cleaned_data["evidence_note"]
        with transaction.atomic():
            if form.cleaned_data["evidence"]:
                hold.evidence = form.cleaned_data["evidence"]
            hold.evidence_note = note
            hold.state = HoldState.CONFIRMED
            hold.confirmed_by = self.request.user
            hold.confirmed_at = timezone.now()
            hold.save()
            self.audit_log().record(
                "hold.confirmed", hold, detail=note[:200], incident=self.incident
            )
        messages.success(self.request, "Hold đã CONFIRMED.")
        return super().form_valid(form)


class NotifyView(IncidentMixin, FormView):
    permission = Permission.NOTIFY_SEND
    form_class = NotificationForm
    template_name = "incidents/notify.html"

    def form_valid(self, form):
        inc = self.incident
        data = form.cleaned_data
        audience = data["audience"]
        try:
            check_notify(inc, audience)
        except TransitionError as error:
            messages.error(self.request, str(error))
            return HttpResponseRedirect(reverse("incident_detail", kwargs={"pk": inc.pk}))
        subject, body = NOTIF_TEMPLATES.get((audience, inc.state), ("Thông báo", ""))
        simulated = audience in (Audience.SUPPLIER, Audience.AUTHORITY)
        with transaction.atomic():
            notification = Notification.objects.create(
                org=self.org,
                incident=inc,
                audience=audience,
                subject=data["subject"] or subject,
                body=data["body"] or body,
                why=data["why"],
                what_next=data["what_next"],
                by_when=data["by_when"],
                evidence_ref=data["evidence_ref"],
                state_at_send=inc.state,
                sent_by=self.request.user,
                simulated_external=simulated,
            )
            self.audit_log().record(
                f"notify.{audience}",
                notification,
                detail=f"sent at {inc.state}" + (" (SIMULATED external)" if simulated else ""),
                incident=inc,
            )
        messages.success(
            self.request,
            f"Đã gửi {audience}."
            + (" (SIMULATED external endpoint — demo only)" if simulated else ""),
        )
        return HttpResponseRedirect(reverse("incident_detail", kwargs={"pk": inc.pk}))
