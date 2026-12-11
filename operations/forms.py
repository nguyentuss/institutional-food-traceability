from django import forms

from operations.models import Delivery, PreparationBatch, RetainedSample, ServingSession


class DeliveryForm(forms.ModelForm):
    # single-page: supplier + invoice + lines as text "product,qty,unit" per line
    lines_text = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 5}),
        help_text="M\u1ed7i d\u00f2ng: t\u00ean m\u00f3n,h\u1ed1i l\u01b0\u1ee3ng,\u0111\u01a1n v\u1ecb (vd: Th\u1ecbt heo,40,kg)",
        required=False,
    )

    class Meta:
        model = Delivery
        fields = ["supplier", "invoice_ref"]


class BatchForm(forms.ModelForm):
    lot_ids = forms.CharField(
        required=False,
        help_text="ID l\u00f4 c\u00e1ch nhau d\u1ea5u ph\u1ea9y (m\u1eb7c \u0111\u1ecbnh: l\u00f4 h\u00f4m nay)",
    )

    class Meta:
        model = PreparationBatch
        fields = ["dish", "kitchen", "notes", "entered_late"]


class SessionForm(forms.ModelForm):
    meal_ids = forms.CharField(
        required=False, help_text="ID m\u00f3n \u0103n c\u00e1ch nhau d\u1ea5u ph\u1ea9y"
    )

    class Meta:
        model = ServingSession
        fields = ["location", "date", "slot", "roster_ref", "headcount", "roster_count", "notes"]


class SampleForm(forms.ModelForm):
    class Meta:
        model = RetainedSample
        fields = ["meal", "batch", "session", "storage_slot"]
