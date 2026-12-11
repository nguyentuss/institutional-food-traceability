from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django import forms
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from kitchentrace.core.enums import LotStatus
from kitchentrace.core.forms import TenantFormMixin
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


def parse_line(number: int, raw: str) -> DeliveryLineInput:
    """Read `product, quantity, unit`. Raises `ValueError` with the line number in the message."""
    parts = [p.strip() for p in raw.split(",")]
    if len(parts) < 2 or not parts[0]:
        raise ValueError(
            _("Dòng %(number)s: cần dạng «tên hàng, số lượng, đơn vị».") % {"number": number}
        )
    try:
        qty = Decimal(parts[1]).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except InvalidOperation:
        raise ValueError(
            _("Dòng %(number)s: số lượng «%(value)s» không phải là số.")
            % {"number": number, "value": parts[1]}
        ) from None
    if not (Decimal(0) <= qty < MAX_QTY):
        raise ValueError(
            _("Dòng %(number)s: số lượng phải từ 0 đến dưới %(max)s.")
            % {"number": number, "max": f"{MAX_QTY:,.0f}"}
        )
    unit = parts[2] if len(parts) > 2 and parts[2] else "kg"
    return DeliveryLineInput(product_name=parts[0], qty_received=qty, unit=unit[:20])


class DeliveryForm(TenantFormMixin, forms.Form):
    supplier = forms.ModelChoiceField(Supplier.objects.all(), label=_("Nhà cung cấp"))
    invoice_ref = forms.CharField(max_length=200, required=False, label=_("Số hóa đơn"))
    lines_text = forms.CharField(
        label=_("Các dòng hàng"),
        widget=forms.Textarea(attrs={"rows": 5}),
        help_text=_(
            "Mỗi dòng: tên hàng, số lượng, đơn vị (ví dụ: Thịt heo, 40, kg). Bỏ trống đơn vị thì dùng kg."
        ),
    )

    def clean_lines_text(self) -> list[DeliveryLineInput]:
        lines, errors = [], []
        for number, raw in enumerate(self.cleaned_data["lines_text"].splitlines(), start=1):
            if not raw.strip():
                continue
            try:
                lines.append(parse_line(number, raw))
            except ValueError as error:
                errors.append(forms.ValidationError(str(error)))
        if errors:
            raise forms.ValidationError(errors)
        if not lines:
            raise forms.ValidationError(_("Cần ít nhất một dòng hàng."))
        return lines


class BatchForm(TenantFormMixin, forms.Form):
    dish = forms.CharField(max_length=200, label=_("Món"))
    kitchen = forms.CharField(max_length=200, initial="Bếp trung tâm", label="Bếp")
    notes = forms.CharField(
        required=False, widget=forms.Textarea(attrs={"rows": 2}), label=_("Ghi chú")
    )
    entered_late = forms.BooleanField(required=False, label=_("Nhập trễ (ghi bù sau ca)"))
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

    def __init__(self, *args, org, **kwargs):
        super().__init__(*args, org=org, **kwargs)
        today = timezone.localdate()
        self.fields["meal"].queryset = self.fields["meal"].queryset.filter(
            date__in=[today, today + timedelta(days=1)]
        )
        self.fields["lots"].queryset = (
            self.fields["lots"].queryset.exclude(status=LotStatus.HELD).order_by("-created_at")
        )
        self.fields["lots"].initial = list(
            self.fields["lots"].queryset.filter(created_at__date=today).values_list("pk", flat=True)
        )

    def clean(self):
        data = super().clean()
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

    def __init__(self, *args, org, **kwargs):
        super().__init__(*args, org=org, **kwargs)
        self.fields["meals"].queryset = self.fields["meals"].queryset.order_by("-date", "name")


class SampleForm(TenantFormMixin, forms.Form):
    meal = forms.ModelChoiceField(Meal.objects.all(), label=_("Món ăn"))
    batch = forms.ModelChoiceField(
        PreparationBatch.objects.all(), required=False, label=_("Mẻ chế biến")
    )
    session = forms.ModelChoiceField(
        ServingSession.objects.all(), required=False, label=_("Buổi ăn")
    )
    storage_slot = forms.CharField(max_length=100, required=False, label=_("Ô tủ lưu mẫu"))

    def __init__(self, *args, org, **kwargs):
        super().__init__(*args, org=org, **kwargs)
        self.fields["meal"].queryset = self.fields["meal"].queryset.order_by("-date", "name")
        self.fields["batch"].queryset = self.fields["batch"].queryset.order_by("-started_at")
        self.fields["session"].queryset = self.fields["session"].queryset.order_by("-date")


class LotCodeForm(TenantFormMixin, forms.Form):
    external_code = forms.CharField(max_length=200, label=_("Mã lô của nhà cung cấp"))


class SampleLinkForm(TenantFormMixin, forms.Form):
    batch = forms.ModelChoiceField(PreparationBatch.objects.all(), label=_("Mẻ chế biến"))
    session = forms.ModelChoiceField(ServingSession.objects.all(), label=_("Buổi ăn"))

    def __init__(self, *args, org, **kwargs):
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

    def __init__(self, *args, org, **kwargs):
        super().__init__(*args, org=org, **kwargs)
        self.fields["batches"].queryset = self.fields["batches"].queryset.order_by("-started_at")


class SessionCountsForm(TenantFormMixin, forms.Form):
    headcount = forms.IntegerField(min_value=0, label=_("Số suất thực tế"))
    roster_count = forms.IntegerField(min_value=0, label=_("Số người trong danh sách"))
    note = forms.CharField(max_length=500, label=_("Lý do điều chỉnh"))
