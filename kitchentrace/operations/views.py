from typing import TYPE_CHECKING, Any
from urllib.parse import urlencode

from django import forms
from django.contrib import messages
from django.db.models import Q, QuerySet
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest
from django.http.response import HttpResponseBase
from django.shortcuts import get_object_or_404, render
from django.urls import reverse, reverse_lazy
from django.utils.functional import cached_property
from django.utils.html import format_html
from django.utils.safestring import SafeString
from django.utils.translation import gettext_lazy as _
from django.views.generic import FormView, ListView, TemplateView, View

from kitchentrace.core.enums import DeliveryState
from kitchentrace.core.errors import DomainError
from kitchentrace.core.policy import POLICY, Permission
from kitchentrace.core.services import TenantService
from kitchentrace.core.views import OrgFormMixin, PolicyRequiredMixin, private_file_response
from kitchentrace.operations.forms import (
    DELIVERY_ROWS,
    MAX_DELIVERY_ROWS,
    BaseDeliveryLineFormSet,
    BatchForm,
    DeliveryForm,
    DeliveryLineForm,
    DeliveryLineFormSet,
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
    Product,
    RetainedSample,
    ServingSession,
)
from kitchentrace.operations.queries import ExceptionQueue, lot_options
from kitchentrace.operations.services import (
    BatchService,
    ReceivingService,
    SampleService,
    SessionService,
)


class ListFilterForm(forms.Form):
    """The `q` and `date` of a capture list. A bad value is dropped, and the list stays open."""

    q = forms.CharField(
        max_length=100,
        required=False,
        label=_("Tìm kiếm"),
        widget=forms.TextInput(attrs={"type": "search"}),
    )
    date = forms.DateField(
        required=False,
        label=_("Ngày"),
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )


if TYPE_CHECKING:
    from django_stubs_ext import StrOrPromise


class FilteredListView(PolicyRequiredMixin, ListView):
    """A capture list with a search field and a date. A subclass names the fields to search."""

    paginate_by = 50
    search_fields: tuple[str, ...] = ()
    date_field = ""

    def base_queryset(self) -> QuerySet[Any]:
        raise NotImplementedError

    @cached_property
    def filters(self) -> ListFilterForm:
        form = ListFilterForm(self.request.GET)
        form.is_valid()
        return form

    def get_queryset(self) -> QuerySet[Any]:
        queryset = self.base_queryset()
        q = self.filters.cleaned_data.get("q", "").strip()
        if q:
            match = Q()
            for field in self.search_fields:
                match |= Q(**{f"{field}__icontains": q})
            queryset = queryset.filter(match)
        day = self.filters.cleaned_data.get("date")
        if day:
            queryset = queryset.filter(**{self.date_field: day})
        return queryset

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        kept = {
            name: value
            for name, value in self.filters.cleaned_data.items()
            if value not in ("", None)
        }
        kept = {name: str(value).strip() for name, value in kept.items()}
        context["filters"] = self.filters
        context["filtered"] = bool(kept)
        context["page_query"] = f"{urlencode(kept)}&" if kept else ""
        return context


class DeliveryListView(FilteredListView):
    permission = Permission.RECEIVING_VIEW
    template_name = "operations/receiving.html"
    context_object_name = "deliveries"
    search_fields = ("supplier__canonical_name", "invoice_ref")
    date_field = "received_at__date"

    def base_queryset(self) -> QuerySet[Any]:
        return (
            Delivery.objects.for_org(self.org).select_related("supplier").order_by("-received_at")
        )


def warning_with_link(
    role: str, text: "StrOrPromise", url_name: str, pk: int, label: "StrOrPromise"
) -> "SafeString | StrOrPromise":
    """The text of a warning, with a link to a resolve page only if the role can open it."""
    if not POLICY.allows(role, Permission.EXCEPTION_RESOLVE):
        return text
    return format_html('{} <a href="{}">{}</a>', text, reverse(url_name, kwargs={"pk": pk}), label)


class DeliveryCreateView(PolicyRequiredMixin, OrgFormMixin, FormView):
    permission = Permission.RECEIVING_CREATE
    form_class = DeliveryForm
    template_name = "operations/receiving_form.html"
    success_url = reverse_lazy("receiving")

    @cached_property
    def formset(self) -> BaseDeliveryLineFormSet:
        if self.request.method == "POST":
            return DeliveryLineFormSet(self.request.POST, self.request.FILES)
        return DeliveryLineFormSet()

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        products = Product.objects.for_org(self.org).order_by("name").values_list("name", flat=True)
        return {
            **super().get_context_data(**kwargs),
            "formset": self.formset,
            "products": products,
            "next_index": len(self.formset.forms),
        }

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        form = self.get_form()
        form_ok, rows_ok = form.is_valid(), self.formset.is_valid()
        if form_ok and rows_ok:
            return self.form_valid(form)
        return self.form_invalid(form)

    def form_valid(self, form: Any) -> HttpResponse:
        service = ReceivingService(org=self.org, actor=self.actor)
        delivery = service.record_delivery(
            supplier=form.cleaned_data["supplier"],
            invoice_ref=form.cleaned_data["invoice_ref"],
            lines=self.formset.to_inputs(),
        )
        if delivery.state == DeliveryState.DUPLICATE_FLAGGED:
            text = _("Cảnh báo trùng: đã có phiếu giao giống hệt hôm nay.")
            messages.warning(
                self.request,
                warning_with_link(
                    self.role,
                    text,
                    "exception_duplicate",
                    delivery.pk,
                    _("Xử lý phiếu nghi trùng"),
                ),
            )
        return super().form_valid(form)


class DeliveryRowView(PolicyRequiredMixin, View):
    """One more empty row of the delivery form, for the button that adds a row."""

    permission = Permission.RECEIVING_CREATE

    def get(self, request: HttpRequest) -> HttpResponse:
        try:
            index = int(request.GET.get("index", DELIVERY_ROWS))
        except ValueError:
            return HttpResponseBadRequest("index")
        if not 0 <= index < MAX_DELIVERY_ROWS:
            return HttpResponseBadRequest("index")
        form = DeliveryLineForm(prefix=f"lines-{index}")
        return render(
            request,
            "operations/_delivery_row.html",
            {"form": form, "index": index, "oob": True, "next_index": index + 1},
        )


class DeliveryLinePhotoView(PolicyRequiredMixin, View):
    permission = Permission.RECEIVING_VIEW

    def get(self, request: HttpRequest, pk: int) -> HttpResponseBase:
        line = get_object_or_404(DeliveryLine.objects.for_org(self.org), pk=pk)
        return private_file_response(line.photo)


class BatchListView(FilteredListView):
    permission = Permission.BATCH_VIEW
    template_name = "operations/batches.html"
    context_object_name = "batches"
    search_fields = ("dish",)
    date_field = "started_at__date"

    def base_queryset(self) -> QuerySet[Any]:
        return PreparationBatch.objects.for_org(self.org).order_by("-started_at")


class BatchCreateView(PolicyRequiredMixin, OrgFormMixin, FormView):
    permission = Permission.BATCH_CREATE
    form_class = BatchForm
    template_name = "operations/batch_form.html"
    success_url = reverse_lazy("batches")

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        form = context["form"]
        context["lots"] = lot_options(self.org, selected=form["lots"].value() or ())
        return context

    def form_valid(self, form: Any) -> HttpResponse:
        data = form.cleaned_data
        BatchService(org=self.org, actor=self.actor).record_batch(
            dish=data["dish"],
            kitchen=data["kitchen"],
            lots=data["lots"],
            notes=data["notes"],
            entered_late=data["entered_late"],
            meal=data["meal"],
            new_meal_name=data["new_meal_name"],
        )
        return super().form_valid(form)


class BatchLotOptionsView(PolicyRequiredMixin, View):
    """The list of lots for the search field of the batch form."""

    permission = Permission.BATCH_CREATE

    def get(self, request: HttpRequest) -> HttpResponse:
        selected = [value for value in request.GET.getlist("lots") if value.isdigit()]
        lots = lot_options(self.org, q=request.GET.get("q", "")[:100], selected=selected)
        return render(request, "operations/_lot_options.html", {"lots": lots})


class SessionListView(FilteredListView):
    permission = Permission.SESSION_VIEW
    template_name = "operations/sessions.html"
    context_object_name = "sessions"
    search_fields = ("location__name",)
    date_field = "date"

    def base_queryset(self) -> QuerySet[Any]:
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

    def get_initial(self) -> dict[str, Any]:
        initial = super().get_initial()
        if self.request.GET.get("date"):
            initial["date"] = self.request.GET["date"]
        return initial

    def form_valid(self, form: Any) -> HttpResponse:
        session = SessionService(org=self.org, actor=self.actor).record_session(**form.cleaned_data)
        if session.headcount_mismatch:
            messages.warning(
                self.request,
                warning_with_link(
                    self.role,
                    _("Lệch sĩ số: số suất thực tế khác danh sách."),
                    "exception_session_counts",
                    session.pk,
                    _("Điều chỉnh sĩ số"),
                ),
            )
        return super().form_valid(form)


class SampleListView(FilteredListView):
    permission = Permission.SAMPLE_VIEW
    template_name = "operations/samples.html"
    context_object_name = "samples"
    search_fields = ("meal__name",)
    date_field = "taken_at__date"

    def base_queryset(self) -> QuerySet[Any]:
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

    def get_initial(self) -> dict[str, Any]:
        initial = super().get_initial()
        if self.request.GET.get("meal"):
            initial["meal"] = self.request.GET["meal"]
        return initial

    def form_valid(self, form: Any) -> HttpResponse:
        SampleService(org=self.org, actor=self.actor).record_sample(**form.cleaned_data)
        return super().form_valid(form)


class ExceptionListView(PolicyRequiredMixin, TemplateView):
    permission = Permission.EXCEPTION_VIEW
    template_name = "operations/exceptions.html"
    limit = 50

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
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
    model: type[Any]
    related: tuple[str, ...] = ()
    heading: "StrOrPromise" = ""
    reason: "StrOrPromise" = ""
    submit_label: "StrOrPromise" = _("Lưu")
    success_message: "StrOrPromise" = _("Đã xử lý ngoại lệ.")

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        self.record_pk = kwargs["pk"]
        return super().dispatch(request, *args, **kwargs)

    @cached_property
    def object(self) -> Any:
        queryset = self.model.objects.for_org(self.org)
        if self.related:
            queryset = queryset.select_related(*self.related)
        return get_object_or_404(queryset, pk=self.record_pk)

    def describe(self) -> list[tuple[Any, Any]]:
        """Pairs of label and value that show the record."""
        raise NotImplementedError

    def act(self, form: Any) -> None:
        raise NotImplementedError

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        return {
            **super().get_context_data(**kwargs),
            "heading": self.heading,
            "reason": self.reason,
            "submit_label": self.submit_label,
            "record": self.describe(),
        }

    def form_valid(self, form: Any) -> HttpResponse:
        try:
            self.act(form)
        except DomainError as error:
            form.add_error(None, str(error))
            return self.form_invalid(form)
        messages.success(self.request, self.success_message)
        return super().form_valid(form)

    def service(self, service_class: type[TenantService]) -> Any:
        return service_class(org=self.org, actor=self.actor)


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

    def describe(self) -> list[tuple[Any, Any]]:
        lot = self.object
        return [
            (_("Lô"), lot),
            (_("Mặt hàng"), lot.product),
            (_("Nhà cung cấp"), lot.supplier or _("NCC chưa rõ")),
            (_("Mã nội bộ"), lot.proxy_code or "-"),
        ]

    def act(self, form: Any) -> None:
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

    def describe(self) -> list[tuple[Any, Any]]:
        sample = self.object
        return [
            (_("Mẫu"), sample.pk),
            (_("Món ăn"), sample.meal),
            (_("Ô tủ lưu mẫu"), sample.storage_slot or "?"),
            (_("Mẻ hiện có"), sample.batch or _("chưa có")),
            (_("Buổi ăn hiện có"), sample.session or _("chưa có")),
        ]

    def act(self, form: Any) -> None:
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

    def describe(self) -> list[tuple[Any, Any]]:
        line = self.object
        return [
            (_("Phiếu giao"), line.delivery),
            (_("Mặt hàng"), line.product),
            (_("Số nhận"), f"{line.qty_received} {line.unit}"),
            (_("Số trên hóa đơn"), f"{line.qty_invoiced} {line.unit}"),
        ]

    def act(self, form: Any) -> None:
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

    def describe(self) -> list[tuple[Any, Any]]:
        delivery = self.object
        return [
            (_("Phiếu"), delivery),
            (_("Nhà cung cấp"), delivery.supplier),
            (_("Phiếu gốc"), delivery.duplicate_of or _("không rõ")),
        ]

    def act(self, form: Any) -> None:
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

    def describe(self) -> list[tuple[Any, Any]]:
        return [(_("Món ăn"), self.object), (_("Ngày"), self.object.date)]

    def act(self, form: Any) -> None:
        self.service(BatchService).link_meal(self.object, batches=form.cleaned_data["batches"])


class SessionCountsView(ResolveView):
    model = ServingSession
    related = ("location",)
    form_class = SessionCountsForm
    heading = _("Điều chỉnh sĩ số buổi ăn")
    reason = _("Số suất thực tế lệch khỏi danh sách quá ngưỡng. Số cũ được giữ trong nhật ký.")
    submit_label = _("Lưu sĩ số")
    success_message = _("Đã điều chỉnh sĩ số.")

    def describe(self) -> list[tuple[Any, Any]]:
        session = self.object
        return [
            (_("Buổi ăn"), session),
            (_("Số suất thực tế"), session.headcount),
            (_("Số người trong danh sách"), session.roster_count),
        ]

    def get_initial(self) -> dict[str, Any]:
        return {"headcount": self.object.headcount, "roster_count": self.object.roster_count}

    def act(self, form: Any) -> None:
        data = form.cleaned_data
        self.service(SessionService).correct_counts(
            self.object,
            headcount=data["headcount"],
            roster_count=data["roster_count"],
            note=data["note"],
        )
