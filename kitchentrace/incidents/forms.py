from django import forms

from kitchentrace.core.enums import HoldState
from kitchentrace.core.forms import TenantFormMixin
from kitchentrace.incidents.models import HoldAction, Incident

SCOPE_KEYS = ("scope_lot", "scope_batch", "scope_meal")


class IncidentReportForm(TenantFormMixin, forms.ModelForm):
    case_count = forms.IntegerField(min_value=1, initial=1, label="Số ca")

    class Meta:
        model = Incident
        fields = [
            "title",
            "case_count",
            "suspect_lots",
            "common_sessions",
            "common_meals",
            "common_meals_note",
            "sample_status",
        ]
        labels = {
            "title": "Tiêu đề",
            "suspect_lots": "Lô nghi ngờ",
            "common_sessions": "Buổi chung",
            "common_meals": "Món chung",
            "common_meals_note": "Ghi chú món chung",
            "sample_status": "Tình trạng mẫu lưu",
        }
        widgets = {
            "common_meals_note": forms.Textarea(attrs={"rows": 2}),
            "sample_status": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, org, **kwargs):
        super().__init__(*args, org=org, **kwargs)
        self.instance.org = org


class HoldForm(TenantFormMixin, forms.ModelForm):
    deadline = forms.DateTimeField(
        required=False,
        label="Hạn hoàn tất",
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
    )

    class Meta:
        model = HoldAction
        fields = ["scope_lot", "scope_batch", "scope_meal", "scope_note", "assignee", "deadline"]
        labels = {
            "scope_lot": "Lô nguyên liệu",
            "scope_batch": "Mẻ chế biến",
            "scope_meal": "Món ăn",
            "scope_note": "Mô tả phạm vi",
            "assignee": "Người phụ trách",
        }

    def __init__(self, *args, org, **kwargs):
        super().__init__(*args, org=org, **kwargs)
        self.instance.org = org

    def _get_validation_exclusions(self):
        # `clean()` owns the two scope rules, so the model constraints must not repeat them.
        return super()._get_validation_exclusions() | set(SCOPE_KEYS) | {"scope_note"}

    def clean(self):
        data = super().clean()
        keys = [k for k in SCOPE_KEYS if data.get(k)]
        if len(keys) > 1:
            raise forms.ValidationError("Chỉ chọn một phạm vi: lô, mẻ hoặc món ăn.")
        if not keys and not (data.get("scope_note") or "").strip():
            raise forms.ValidationError("Chọn một lô, mẻ hoặc món ăn, hoặc ghi mô tả phạm vi.")
        return data

    def save(self, commit=True):
        hold = super().save(commit=False)
        hold.state = HoldState.ASSIGNED if hold.assignee_id else HoldState.PENDING
        if commit:
            hold.save()
        return hold
