from django import forms

from kitchentrace.operations.models import (
    Delivery,
    PreparationBatch,
    RetainedSample,
    ServingSession,
)


class DeliveryForm(forms.ModelForm):
    # single-page: supplier + invoice + lines as text "product,qty,unit" per line
    lines_text = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 5}),
        help_text="Mỗi dòng: tên món,hối lượng,đơn vị (vd: Thịt heo,40,kg)",
        required=False,
    )

    class Meta:
        model = Delivery
        fields = ["supplier", "invoice_ref"]


class BatchForm(forms.ModelForm):
    lot_ids = forms.CharField(
        required=False,
        help_text="ID lô cách nhau dấu phẩy (mặc định: lô hôm nay)",
    )

    class Meta:
        model = PreparationBatch
        fields = ["dish", "kitchen", "notes", "entered_late"]


class SessionForm(forms.ModelForm):
    meal_ids = forms.CharField(required=False, help_text="ID món ăn cách nhau dấu phẩy")

    class Meta:
        model = ServingSession
        fields = ["location", "date", "slot", "roster_ref", "headcount", "roster_count", "notes"]


class SampleForm(forms.ModelForm):
    class Meta:
        model = RetainedSample
        fields = ["meal", "batch", "session", "storage_slot"]
