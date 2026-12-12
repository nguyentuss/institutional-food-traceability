from datetime import timedelta
from decimal import Decimal
from typing import Any, cast

from django import forms
from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.forms import BaseFormSet, formset_factory
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from kitchentrace.accounts.models import Organization
from kitchentrace.core.enums import LotStatus
from kitchentrace.core.forms import TenantFormMixin
from kitchentrace.evidence.storage import validate_upload
from kitchentrace.operations.models import (
    Lot,
    Meal,
    PreparationBatch,
    ServingLocation,
    ServingSession,
    Supplier,
)
from kitchentrace.operations.services import DeliveryLineInput

MAX_QTY = Decimal("100000000")
DELIVERY_ROWS = 5
MAX_DELIVERY_ROWS = 50
UNITS = [
    ("kg", "kg"),
    ("g", "g"),
    ("l", "l"),
    ("ml", "ml"),
    ("cái", _("cái")),
    ("hộp", _("hộp")),
    ("túi", _("túi")),
]


class DeliveryForm(TenantFormMixin, forms.Form):
    supplier = forms.ModelChoiceField(Supplier.objects.all(), label=_("Nhà cung cấp"))
    invoice_ref = forms.CharField(max_length=200, required=False, label=_("Số hóa đơn"))


class DeliveryLineForm(forms.Form):
    """One row of the delivery. A row with no product name and no quantity is empty."""

    use_required_attribute = False  # an empty row must submit

    product_name = forms.CharField(
        max_length=200,
        required=False,
        label=_("Tên hàng"),
        widget=forms.TextInput(attrs={"list": "product-list", "autocomplete": "off"}),
    )
    qty_received = forms.DecimalField(
        required=False,
        min_value=0,
        max_digits=10,
        decimal_places=2,
        label=_("Số nhận"),
        widget=forms.NumberInput(attrs={"inputmode": "decimal"}),
    )
    unit = forms.ChoiceField(choices=UNITS, initial="kg", label=_("Đơn vị"))
    qty_invoiced = forms.DecimalField(
        required=False,
        min_value=0,
        max_digits=10,
        decimal_places=2,
        label=_("Số trên hóa đơn"),
        widget=forms.NumberInput(attrs={"inputmode": "decimal"}),
    )
    lot_code = forms.CharField(max_length=200, required=False, label=_("Mã lô nhà cung cấp"))
    rejected = forms.BooleanField(required=False, label=_("Trả lại hàng này"))
    reject_reason = forms.CharField(max_length=300, required=False, label=_("Lý do trả hàng"))
    photo = forms.FileField(
        required=False,
        label=_("Ảnh hàng"),
        validators=[validate_upload],
        widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png", "capture": "environment"}),
    )

    def has_changed(self) -> bool:
        text = ("product_name", "qty_received", "qty_invoiced", "lot_code")
        return (
            any(str(self.data.get(self.add_prefix(name), "")).strip() for name in text)
            or bool(self.data.get(self.add_prefix("rejected")))
            or bool(self.files.get(self.add_prefix("photo")))
        )

    def clean(self) -> dict[str, Any]:
        data = super().clean() or {}
        if not (data.get("product_name") or "").strip():
            self.add_error("product_name", _("Cần nhập tên hàng."))
        if data.get("qty_received") is None and "qty_received" not in self.errors:
            self.add_error("qty_received", _("Cần nhập số lượng nhận."))
        if data.get("rejected") and not (data.get("reject_reason") or "").strip():
            self.add_error("reject_reason", _("Cần ghi lý do trả hàng."))
        return data

    def to_input(self) -> DeliveryLineInput:
        data = self.cleaned_data
        return DeliveryLineInput(
            product_name=data["product_name"].strip(),
            qty_received=data["qty_received"],
            unit=data["unit"],
            qty_invoiced=data["qty_invoiced"],
            lot_code=data["lot_code"].strip(),
            rejected=data["rejected"],
            reject_reason=data["reject_reason"].strip() if data["rejected"] else "",
            photo=data["photo"],
        )


class BaseDeliveryLineFormSet(BaseFormSet):
    @classmethod
    def get_default_prefix(cls) -> str:
        return "lines"

    def filled_forms(self) -> list[DeliveryLineForm]:
        return [form for form in self.forms if form.has_changed()]

    def clean(self) -> None:
        if not self.filled_forms():
            raise ValidationError(_("Cần ít nhất một dòng hàng."))

    def to_inputs(self) -> list[DeliveryLineInput]:
        return [form.to_input() for form in self.filled_forms()]


DeliveryLineFormSet = cast(
    type[BaseDeliveryLineFormSet],
    formset_factory(
        DeliveryLineForm,
        formset=BaseDeliveryLineFormSet,
        extra=DELIVERY_ROWS,
        max_num=MAX_DELIVERY_ROWS,
        validate_max=True,
    ),
)


class BatchForm(TenantFormMixin, forms.Form):
    dish = forms.CharField(max_length=200, label=_("Món"))
    kitchen = forms.CharField(max_length=200, initial="Bếp trung tâm", label="Bếp")
    notes = forms.CharField(
        required=False, widget=forms.Textarea(attrs={"rows": 2}), label=_("Ghi chú")
    )
    entered_late = forms.BooleanField(
        required=False,
        label=_("Nhập trễ (ghi bù sau ca)"),
        help_text=_("Mẻ nhập trễ chỉ được ghi là «có thể», không phải «đã xác nhận»."),
    )
    lots = forms.ModelMultipleChoiceField(
        Lot.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label=_("Lô nguyên liệu"),
        help_text=_("Lô hôm nay đã chọn sẵn. Bỏ chọn lô không dùng."),
    )
    meal = forms.ModelChoiceField(
        Meal.objects.all(),
        required=False,
        label=_("Món ăn đã có"),
        help_text=_("Món của hôm nay và ngày mai. Bỏ trống nếu chưa biết."),
    )
    new_meal_name = forms.CharField(max_length=200, required=False, label=_("Hoặc tên món ăn mới"))

    def __init__(self, *args: Any, org: Organization, **kwargs: Any) -> None:
        super().__init__(*args, org=org, **kwargs)
        today = timezone.localdate()
        self.fields["meal"].queryset = self.fields["meal"].queryset.filter(
            date__in=[today, today + timedelta(days=1)]
        )
        self.fields["lots"].queryset = (
            self.fields["lots"]
            .queryset.exclude(status__in=(LotStatus.HELD, LotStatus.DISCARDED))
            .order_by("-created_at")
        )
        self.fields["lots"].initial = list(
            self.fields["lots"].queryset.filter(created_at__date=today).values_list("pk", flat=True)
        )

    def clean(self) -> dict[str, Any]:
        data = super().clean() or {}
        if data.get("meal") and (data.get("new_meal_name") or "").strip():
            self.add_error(
                "new_meal_name", _("Chọn món đã có hoặc nhập tên món mới, không điền cả hai.")
            )
        return data


class SessionForm(TenantFormMixin, forms.Form):
    location = forms.ModelChoiceField(ServingLocation.objects.all(), label=_("Điểm phục vụ"))
    date = forms.DateField(
        initial=timezone.localdate,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        label=_("Ngày"),
    )
    slot = forms.CharField(max_length=50, initial="trưa", label="Ca")
    roster_ref = forms.CharField(max_length=200, required=False, label=_("Mã danh sách"))
    headcount = forms.IntegerField(min_value=0, label=_("Số suất thực tế"))
    roster_count = forms.IntegerField(min_value=0, label=_("Số người trong danh sách"))
    notes = forms.CharField(
        required=False, widget=forms.Textarea(attrs={"rows": 2}), label=_("Ghi chú")
    )
    meals = forms.ModelMultipleChoiceField(
        Meal.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label=_("Món ăn phục vụ"),
    )

    def __init__(self, *args: Any, org: Organization, **kwargs: Any) -> None:
        super().__init__(*args, org=org, **kwargs)
        self.fields["meals"].queryset = self.fields["meals"].queryset.order_by("-date", "name")
        self.fields["date"].widget.attrs.update(
            {
                "hx-get": reverse("session_new"),
                "hx-trigger": "change",
                "hx-target": "#meal-choices",
                "hx-select": "#meal-choices",
                "hx-swap": "outerHTML",
            }
        )

    def meals_of_date(self) -> QuerySet[Meal]:
        """The meals of the selected date with their dishes. Any meal of the organization is valid."""
        try:
            day = self.fields["date"].to_python(self["date"].value())
        except ValidationError:
            day = None
        return (
            self.fields["meals"]
            .queryset.filter(date=day or timezone.localdate())
            .prefetch_related("batches")
        )

    def chosen_meals(self) -> set[str]:
        return {str(value) for value in (self["meals"].value() or [])}


class SampleForm(TenantFormMixin, forms.Form):
    meal = forms.ModelChoiceField(Meal.objects.all(), label=_("Món ăn"))
    batch = forms.ModelChoiceField(
        PreparationBatch.objects.all(), required=False, label=_("Mẻ chế biến")
    )
    session = forms.ModelChoiceField(
        ServingSession.objects.all(), required=False, label=_("Buổi ăn")
    )
    storage_slot = forms.CharField(max_length=100, required=False, label=_("Ô tủ lưu mẫu"))

    def __init__(self, *args: Any, org: Organization, **kwargs: Any) -> None:
        super().__init__(*args, org=org, **kwargs)
        meals = self.fields["meal"].queryset.order_by("-date", "name")
        self.fields["meal"].queryset = meals
        self.fields["meal"].widget.attrs.update(
            {
                "hx-get": reverse("sample_new"),
                "hx-trigger": "change",
                "hx-target": "#sample-fields",
                "hx-select": "#sample-fields",
                "hx-swap": "outerHTML",
            }
        )
        batches = self.fields["batch"].queryset.order_by("-started_at")
        sessions = self.fields["session"].queryset.order_by("-date")
        meal = self._chosen_meal(meals)
        if meal is not None:
            batches = batches.filter(meals=meal)
            sessions = sessions.filter(meals=meal)
            if not self.is_bound and len(batches) == 1 and len(sessions) == 1:
                self.initial.setdefault("batch", batches[0].pk)
                self.initial.setdefault("session", sessions[0].pk)
        self.fields["batch"].queryset = batches
        self.fields["session"].queryset = sessions

    def _chosen_meal(self, meals: QuerySet[Meal]) -> Meal | None:
        raw: Any = (
            self.data.get(self.add_prefix("meal")) if self.is_bound else self.initial.get("meal")
        )
        try:
            return meals.filter(pk=int(raw)).first()
        except (TypeError, ValueError):
            return None


class LotCodeForm(TenantFormMixin, forms.Form):
    external_code = forms.CharField(max_length=200, label=_("Mã lô của nhà cung cấp"))


class SampleLinkForm(TenantFormMixin, forms.Form):
    batch = forms.ModelChoiceField(PreparationBatch.objects.all(), label=_("Mẻ chế biến"))
    session = forms.ModelChoiceField(ServingSession.objects.all(), label=_("Buổi ăn"))

    def __init__(self, *args: Any, org: Organization, **kwargs: Any) -> None:
        super().__init__(*args, org=org, **kwargs)
        self.fields["batch"].queryset = self.fields["batch"].queryset.order_by("-started_at")
        self.fields["session"].queryset = (
            self.fields["session"].queryset.select_related("location").order_by("-date")
        )


class LineSettleForm(TenantFormMixin, forms.Form):
    qty_settled = forms.DecimalField(
        min_value=0, max_value=MAX_QTY, max_digits=10, decimal_places=2, label=_("Số lượng chốt")
    )
    note = forms.CharField(max_length=300, label=_("Lý do chốt số lượng"))


class DuplicateResolveForm(TenantFormMixin, forms.Form):
    ACTIONS = [
        ("dismiss", _("Không trùng: giữ cả hai phiếu")),
        ("merge", _("Trùng thật: gộp vào phiếu gốc và hủy các lô của phiếu này")),
    ]

    action = forms.ChoiceField(choices=ACTIONS, widget=forms.RadioSelect, label=_("Cách xử lý"))
    note = forms.CharField(
        max_length=500, widget=forms.Textarea(attrs={"rows": 2}), label=_("Ghi chú")
    )


class MealBatchLinkForm(TenantFormMixin, forms.Form):
    batches = forms.ModelMultipleChoiceField(
        PreparationBatch.objects.all(),
        widget=forms.CheckboxSelectMultiple,
        label=_("Mẻ chế biến của món này"),
    )

    def __init__(self, *args: Any, org: Organization, **kwargs: Any) -> None:
        super().__init__(*args, org=org, **kwargs)
        self.fields["batches"].queryset = self.fields["batches"].queryset.order_by("-started_at")


class SessionCountsForm(TenantFormMixin, forms.Form):
    headcount = forms.IntegerField(min_value=0, label=_("Số suất thực tế"))
    roster_count = forms.IntegerField(min_value=0, label=_("Số người trong danh sách"))
    note = forms.CharField(max_length=500, label=_("Lý do điều chỉnh"))
