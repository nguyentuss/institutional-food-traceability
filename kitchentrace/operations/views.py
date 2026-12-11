from django.contrib import messages
from django.shortcuts import get_object_or_404
from django.urls import reverse_lazy
from django.utils.translation import gettext as _
from django.views.generic import FormView, ListView, TemplateView, View

from kitchentrace.core.enums import DeliveryState
from kitchentrace.core.policy import Permission
from kitchentrace.core.views import OrgFormMixin, PolicyRequiredMixin, private_file_response
from kitchentrace.operations.forms import BatchForm, DeliveryForm, SampleForm, SessionForm
from kitchentrace.operations.models import (
    Delivery,
    DeliveryLine,
    PreparationBatch,
    RetainedSample,
    ServingSession,
)
from kitchentrace.operations.queries import ExceptionQueue
from kitchentrace.operations.services import (
    BatchService,
    ReceivingService,
    SampleService,
    SessionService,
)


class DeliveryListView(PolicyRequiredMixin, ListView):
    permission = Permission.RECEIVING_VIEW
    template_name = "operations/receiving.html"
    context_object_name = "deliveries"
    paginate_by = 50

    def get_queryset(self):
        return (
            Delivery.objects.for_org(self.org).select_related("supplier").order_by("-received_at")
        )


class DeliveryCreateView(PolicyRequiredMixin, OrgFormMixin, FormView):
    permission = Permission.RECEIVING_CREATE
    form_class = DeliveryForm
    template_name = "operations/receiving_form.html"
    success_url = reverse_lazy("receiving")

    def form_valid(self, form):
        service = ReceivingService(org=self.org, actor=self.request.user)
        delivery = service.record_delivery(
            supplier=form.cleaned_data["supplier"],
            invoice_ref=form.cleaned_data["invoice_ref"],
            lines=form.cleaned_data["lines_text"],
        )
        if delivery.state == DeliveryState.DUPLICATE_FLAGGED:
            messages.warning(self.request, _("Cảnh báo trùng: đã có phiếu giao giống hệt hôm nay."))
        return super().form_valid(form)


class DeliveryLinePhotoView(PolicyRequiredMixin, View):
    permission = Permission.RECEIVING_VIEW

    def get(self, request, pk):
        line = get_object_or_404(DeliveryLine.objects.for_org(self.org), pk=pk)
        return private_file_response(line.photo)


class BatchListView(PolicyRequiredMixin, ListView):
    permission = Permission.BATCH_VIEW
    template_name = "operations/batches.html"
    context_object_name = "batches"
    paginate_by = 50

    def get_queryset(self):
        return PreparationBatch.objects.for_org(self.org).order_by("-started_at")


class BatchCreateView(PolicyRequiredMixin, OrgFormMixin, FormView):
    permission = Permission.BATCH_CREATE
    form_class = BatchForm
    template_name = "operations/batch_form.html"
    success_url = reverse_lazy("batches")

    def form_valid(self, form):
        data = form.cleaned_data
        BatchService(org=self.org, actor=self.request.user).record_batch(
            dish=data["dish"],
            kitchen=data["kitchen"],
            lots=data["lots"],
            notes=data["notes"],
            entered_late=data["entered_late"],
            meal=data["meal"],
            new_meal_name=data["new_meal_name"],
        )
        return super().form_valid(form)


class SessionListView(PolicyRequiredMixin, ListView):
    permission = Permission.SESSION_VIEW
    template_name = "operations/sessions.html"
    context_object_name = "sessions"
    paginate_by = 50

    def get_queryset(self):
        return (
            ServingSession.objects.for_org(self.org)
            .select_related("location")
            .order_by("-date", "-pk")
        )


class SessionCreateView(PolicyRequiredMixin, OrgFormMixin, FormView):
    permission = Permission.SESSION_CREATE
    form_class = SessionForm
    template_name = "operations/session_form.html"
    success_url = reverse_lazy("sessions")

    def form_valid(self, form):
        session = SessionService(org=self.org, actor=self.request.user).record_session(
            **form.cleaned_data
        )
        if session.headcount_mismatch:
            messages.warning(self.request, _("Lệch sĩ số: số suất thực tế khác danh sách."))
        return super().form_valid(form)


class SampleListView(PolicyRequiredMixin, ListView):
    permission = Permission.SAMPLE_VIEW
    template_name = "operations/samples.html"
    context_object_name = "samples"
    paginate_by = 50

    def get_queryset(self):
        return (
            RetainedSample.objects.for_org(self.org)
            .select_related("meal", "batch", "session__location")
            .order_by("-taken_at")
        )


class SampleCreateView(PolicyRequiredMixin, OrgFormMixin, FormView):
    permission = Permission.SAMPLE_CREATE
    form_class = SampleForm
    template_name = "operations/sample_form.html"
    success_url = reverse_lazy("samples")

    def form_valid(self, form):
        SampleService(org=self.org, actor=self.request.user).record_sample(**form.cleaned_data)
        return super().form_valid(form)


class ExceptionListView(PolicyRequiredMixin, TemplateView):
    permission = Permission.EXCEPTION_VIEW
    template_name = "operations/exceptions.html"
    limit = 50

    def get_context_data(self, **kwargs):
        queue = ExceptionQueue(self.org)
        return {
            **super().get_context_data(**kwargs),
            "missing_lots": queue.lots_without_code()[: self.limit],
            "unlinked_samples": queue.unlinked_samples()[: self.limit],
            "conflicts": queue.open_conflicts()[: self.limit],
            "dupes": queue.flagged_duplicates()[: self.limit],
            "mismatches": queue.headcount_mismatches()[: self.limit],
            "late": queue.late_batches()[: self.limit],
            "nobatch_meals": queue.meals_without_batch()[: self.limit],
        }
