from django.contrib import messages
from django.shortcuts import get_object_or_404
from django.urls import reverse_lazy
from django.utils.functional import cached_property
from django.utils.translation import gettext_lazy as _
from django.views.generic import FormView, ListView, TemplateView, View

from kitchentrace.core.enums import DeliveryState
from kitchentrace.core.errors import DomainError
from kitchentrace.core.policy import Permission
from kitchentrace.core.views import OrgFormMixin, PolicyRequiredMixin, private_file_response
from kitchentrace.operations.forms import (
    BatchForm,
    DeliveryForm,
    DuplicateResolveForm,
    LineSettleForm,
    LotCodeForm,
    MealBatchLinkForm,
    SampleForm,
    SampleLinkForm,
    SessionCountsForm,
    SessionForm,
)
from kitchentrace.operations.models import (
    Delivery,
    DeliveryLine,
    Lot,
    Meal,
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
        limit = self.limit
        return {
            **super().get_context_data(**kwargs),
            "missing_lots": queue.lots_without_code().select_related("product", "supplier")[:limit],
            "unlinked_samples": queue.unlinked_samples().select_related("meal")[:limit],
            "conflicts": queue.open_conflicts().select_related("product")[:limit],
            "dupes": queue.flagged_duplicates().select_related("supplier")[:limit],
            "mismatches": queue.headcount_mismatches().select_related("location")[:limit],
            "late": queue.late_batches()[:limit],
            "nobatch_meals": queue.meals_without_batch()[:limit],
        }


class ResolveView(PolicyRequiredMixin, OrgFormMixin, FormView):
    """One page for one exception action. A subclass names the record, the form, and the action."""

    permission = Permission.EXCEPTION_RESOLVE
    template_name = "operations/exception_resolve.html"
    success_url = reverse_lazy("exceptions")
    model = None
    related: tuple[str, ...] = ()
    heading = ""
    reason = ""
    submit_label = _("Lưu")
    success_message = _("Đã xử lý ngoại lệ.")

    def dispatch(self, request, *args, **kwargs):
        self.record_pk = kwargs["pk"]
        return super().dispatch(request, *args, **kwargs)

    @cached_property
    def object(self):
        queryset = self.model.objects.for_org(self.org)
        if self.related:
            queryset = queryset.select_related(*self.related)
        return get_object_or_404(queryset, pk=self.record_pk)

    def describe(self):
        """Pairs of label and value that show the record."""
        raise NotImplementedError

    def act(self, form):
        raise NotImplementedError

    def get_context_data(self, **kwargs):
        return {
            **super().get_context_data(**kwargs),
            "heading": self.heading,
            "reason": self.reason,
            "submit_label": self.submit_label,
            "record": self.describe(),
        }

    def form_valid(self, form):
        try:
            self.act(form)
        except DomainError as error:
            form.add_error(None, str(error))
            return self.form_invalid(form)
        messages.success(self.request, self.success_message)
        return super().form_valid(form)

    def service(self, service_class):
        return service_class(org=self.org, actor=self.request.user)


class LotCodeView(ResolveView):
    model = Lot
    related = ("product", "supplier")
    form_class = LotCodeForm
    heading = _("Nhập mã lô của nhà cung cấp")
    reason = _(
        "Lô chỉ có mã nội bộ nên chuỗi truy vết dừng ở mức proxy. "
        "Mã nội bộ vẫn được giữ sau khi nhập mã nhà cung cấp."
    )
    submit_label = _("Lưu mã lô")
    success_message = _("Đã lưu mã lô của nhà cung cấp.")

    def describe(self):
        lot = self.object
        return [
            (_("Lô"), lot),
            (_("Mặt hàng"), lot.product),
            (_("Nhà cung cấp"), lot.supplier or _("NCC chưa rõ")),
            (_("Mã nội bộ"), lot.proxy_code or "-"),
        ]

    def act(self, form):
        self.service(ReceivingService).set_lot_code(
            self.object, external_code=form.cleaned_data["external_code"]
        )


class SampleLinkView(ResolveView):
    model = RetainedSample
    related = ("meal", "batch", "session__location")
    form_class = SampleLinkForm
    heading = _("Gắn mẫu với mẻ và buổi ăn")
    reason = _("Mẫu chưa gắn mẻ hoặc buổi ăn thì không quy được về món khi thu giữ.")
    submit_label = _("Gắn mẫu")
    success_message = _("Đã gắn mẫu với mẻ và buổi ăn.")

    def describe(self):
        sample = self.object
        return [
            (_("Mẫu"), sample.pk),
            (_("Món ăn"), sample.meal),
            (_("Ô tủ lưu mẫu"), sample.storage_slot or "?"),
            (_("Mẻ hiện có"), sample.batch or _("chưa có")),
            (_("Buổi ăn hiện có"), sample.session or _("chưa có")),
        ]

    def act(self, form):
        self.service(SampleService).link_sample(
            self.object, batch=form.cleaned_data["batch"], session=form.cleaned_data["session"]
        )


class LineSettleView(ResolveView):
    model = DeliveryLine
    related = ("product", "delivery")
    form_class = LineSettleForm
    heading = _("Chốt số lượng của dòng hàng")
    reason = _(
        "Số nhận và số trên hóa đơn khác nhau. Cả hai số đều được giữ, số chốt được ghi thêm."
    )
    submit_label = _("Chốt số lượng")
    success_message = _("Đã chốt số lượng.")

    def describe(self):
        line = self.object
        return [
            (_("Phiếu giao"), line.delivery),
            (_("Mặt hàng"), line.product),
            (_("Số nhận"), f"{line.qty_received} {line.unit}"),
            (_("Số trên hóa đơn"), f"{line.qty_invoiced} {line.unit}"),
        ]

    def act(self, form):
        self.service(ReceivingService).settle_conflict(
            self.object,
            qty_settled=form.cleaned_data["qty_settled"],
            note=form.cleaned_data["note"],
        )


class DuplicateResolveView(ResolveView):
    model = Delivery
    related = ("supplier", "duplicate_of")
    form_class = DuplicateResolveForm
    heading = _("Xử lý phiếu nghi trùng")
    reason = _("Cùng nhà cung cấp, cùng ngày và cùng mặt hàng với một phiếu đã có.")
    submit_label = _("Lưu xử lý")
    success_message = _("Đã xử lý phiếu nghi trùng.")

    def describe(self):
        delivery = self.object
        return [
            (_("Phiếu"), delivery),
            (_("Nhà cung cấp"), delivery.supplier),
            (_("Phiếu gốc"), delivery.duplicate_of or _("không rõ")),
        ]

    def act(self, form):
        service = self.service(ReceivingService)
        note = form.cleaned_data["note"]
        if form.cleaned_data["action"] == "merge":
            service.merge_duplicate(self.object, note=note)
        else:
            service.dismiss_duplicate(self.object, note=note)


class MealBatchLinkView(ResolveView):
    model = Meal
    form_class = MealBatchLinkForm
    heading = _("Gắn món ăn với mẻ chế biến")
    reason = _("Món ăn không gắn mẻ nào nên truy ngược sẽ dừng ở khoảng trống.")
    submit_label = _("Gắn mẻ")
    success_message = _("Đã gắn món ăn với mẻ chế biến.")

    def describe(self):
        return [(_("Món ăn"), self.object), (_("Ngày"), self.object.date)]

    def act(self, form):
        self.service(BatchService).link_meal(self.object, batches=form.cleaned_data["batches"])


class SessionCountsView(ResolveView):
    model = ServingSession
    related = ("location",)
    form_class = SessionCountsForm
    heading = _("Điều chỉnh sĩ số buổi ăn")
    reason = _("Số suất thực tế lệch khỏi danh sách quá ngưỡng. Số cũ được giữ trong nhật ký.")
    submit_label = _("Lưu sĩ số")
    success_message = _("Đã điều chỉnh sĩ số.")

    def describe(self):
        session = self.object
        return [
            (_("Buổi ăn"), session),
            (_("Số suất thực tế"), session.headcount),
            (_("Số người trong danh sách"), session.roster_count),
        ]

    def get_initial(self):
        return {"headcount": self.object.headcount, "roster_count": self.object.roster_count}

    def act(self, form):
        data = form.cleaned_data
        self.service(SessionService).correct_counts(
            self.object,
            headcount=data["headcount"],
            roster_count=data["roster_count"],
            note=data["note"],
        )
