from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django import forms
from django.utils import timezone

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
        raise ValueError(f"Dòng {number}: cần dạng «tên hàng, số lượng, đơn vị».")
    try:
        qty = Decimal(parts[1]).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except InvalidOperation:
        raise ValueError(f"Dòng {number}: số lượng «{parts[1]}» không phải là số.") from None
    if not (Decimal(0) <= qty < MAX_QTY):
        raise ValueError(f"Dòng {number}: số lượng phải từ 0 đến dưới {MAX_QTY:,.0f}.")
    unit = parts[2] if len(parts) > 2 and parts[2] else "kg"
    return DeliveryLineInput(product_name=parts[0], qty_received=qty, unit=unit[:20])


class DeliveryForm(TenantFormMixin, forms.Form):
    supplier = forms.ModelChoiceField(Supplier.objects.all(), label="Nhà cung cấp")
    invoice_ref = forms.CharField(max_length=200, required=False, label="Số hóa đơn")
    lines_text = forms.CharField(
        label="Các dòng hàng",
        widget=forms.Textarea(attrs={"rows": 5}),
        help_text="Mỗi dòng: tên hàng, số lượng, đơn vị (ví dụ: Thịt heo, 40, kg). Bỏ trống đơn vị thì dùng kg.",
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
            raise forms.ValidationError("Cần ít nhất một dòng hàng.")
        return lines


class BatchForm(TenantFormMixin, forms.Form):
    dish = forms.CharField(max_length=200, label="Món")
    kitchen = forms.CharField(max_length=200, initial="Bếp trung tâm", label="Bếp")
    notes = forms.CharField(
        required=False, widget=forms.Textarea(attrs={"rows": 2}), label="Ghi chú"
    )
    entered_late = forms.BooleanField(required=False, label="Nhập trễ (ghi bù sau ca)")
    lots = forms.ModelMultipleChoiceField(
        Lot.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Lô nguyên liệu",
        help_text="Lô hôm nay đã chọn sẵn. Bỏ chọn lô không dùng.",
    )
    meal = forms.ModelChoiceField(
        Meal.objects.all(),
        required=False,
        label="Món ăn đã có",
        help_text="Món của hôm nay và ngày mai. Bỏ trống nếu chưa biết.",
    )
    new_meal_name = forms.CharField(max_length=200, required=False, label="Hoặc tên món ăn mới")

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
                "new_meal_name", "Chọn món đã có hoặc nhập tên món mới, không điền cả hai."
            )
        return data


class SessionForm(TenantFormMixin, forms.Form):
    location = forms.ModelChoiceField(ServingLocation.objects.all(), label="Điểm phục vụ")
    date = forms.DateField(
        initial=timezone.localdate,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        label="Ngày",
    )
    slot = forms.CharField(max_length=50, initial="trưa", label="Ca")
    roster_ref = forms.CharField(max_length=200, required=False, label="Mã danh sách")
    headcount = forms.IntegerField(min_value=0, label="Số suất thực tế")
    roster_count = forms.IntegerField(min_value=0, label="Số người trong danh sách")
    notes = forms.CharField(
        required=False, widget=forms.Textarea(attrs={"rows": 2}), label="Ghi chú"
    )
    meals = forms.ModelMultipleChoiceField(
        Meal.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Món ăn phục vụ",
    )

    def __init__(self, *args, org, **kwargs):
        super().__init__(*args, org=org, **kwargs)
        self.fields["meals"].queryset = self.fields["meals"].queryset.order_by("-date", "name")


class SampleForm(TenantFormMixin, forms.Form):
    meal = forms.ModelChoiceField(Meal.objects.all(), label="Món ăn")
    batch = forms.ModelChoiceField(
        PreparationBatch.objects.all(), required=False, label="Mẻ chế biến"
    )
    session = forms.ModelChoiceField(ServingSession.objects.all(), required=False, label="Buổi ăn")
    storage_slot = forms.CharField(max_length=100, required=False, label="Ô tủ lưu mẫu")

    def __init__(self, *args, org, **kwargs):
        super().__init__(*args, org=org, **kwargs)
        self.fields["meal"].queryset = self.fields["meal"].queryset.order_by("-date", "name")
        self.fields["batch"].queryset = self.fields["batch"].queryset.order_by("-started_at")
        self.fields["session"].queryset = self.fields["session"].queryset.order_by("-date")


class LotCodeForm(TenantFormMixin, forms.Form):
    external_code = forms.CharField(max_length=200, label="Mã lô của nhà cung cấp")


class SampleLinkForm(TenantFormMixin, forms.Form):
    batch = forms.ModelChoiceField(PreparationBatch.objects.all(), label="Mẻ chế biến")
    session = forms.ModelChoiceField(ServingSession.objects.all(), label="Buổi ăn")

    def __init__(self, *args, org, **kwargs):
        super().__init__(*args, org=org, **kwargs)
        self.fields["batch"].queryset = self.fields["batch"].queryset.order_by("-started_at")
        self.fields["session"].queryset = (
            self.fields["session"].queryset.select_related("location").order_by("-date")
        )


class LineSettleForm(TenantFormMixin, forms.Form):
    qty_settled = forms.DecimalField(
        min_value=0, max_value=MAX_QTY, max_digits=10, decimal_places=2, label="Số lượng chốt"
    )
    note = forms.CharField(max_length=300, label="Lý do chốt số lượng")


class DuplicateResolveForm(TenantFormMixin, forms.Form):
    ACTIONS = [
        ("dismiss", "Không trùng: giữ cả hai phiếu"),
        ("merge", "Trùng thật: gộp vào phiếu gốc và hủy các lô của phiếu này"),
    ]

    action = forms.ChoiceField(choices=ACTIONS, widget=forms.RadioSelect, label="Cách xử lý")
    note = forms.CharField(
        max_length=500, widget=forms.Textarea(attrs={"rows": 2}), label="Ghi chú"
    )


class MealBatchLinkForm(TenantFormMixin, forms.Form):
    batches = forms.ModelMultipleChoiceField(
        PreparationBatch.objects.all(),
        widget=forms.CheckboxSelectMultiple,
        label="Mẻ chế biến của món này",
    )

    def __init__(self, *args, org, **kwargs):
        super().__init__(*args, org=org, **kwargs)
        self.fields["batches"].queryset = self.fields["batches"].queryset.order_by("-started_at")


class SessionCountsForm(TenantFormMixin, forms.Form):
    headcount = forms.IntegerField(min_value=0, label="Số suất thực tế")
    roster_count = forms.IntegerField(min_value=0, label="Số người trong danh sách")
    note = forms.CharField(max_length=500, label="Lý do điều chỉnh")
