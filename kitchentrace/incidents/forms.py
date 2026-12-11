from django import forms
from django.utils.translation import gettext_lazy as _

from kitchentrace.core.enums import Audience, IncidentState
from kitchentrace.core.forms import TenantFormMixin
from kitchentrace.evidence.storage import validate_upload
from kitchentrace.incidents.models import HoldAction, Incident

SCOPE_KEYS = ("scope_lot", "scope_batch", "scope_meal")


class IncidentReportForm(TenantFormMixin, forms.ModelForm):
    case_count = forms.IntegerField(min_value=1, initial=1, label=_("Số ca"))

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
            "title": _("Tiêu đề"),
            "suspect_lots": _("Lô nghi ngờ"),
            "common_sessions": _("Buổi chung"),
            "common_meals": _("Món chung"),
            "common_meals_note": _("Ghi chú món chung"),
            "sample_status": _("Tình trạng mẫu lưu"),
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
        label=_("Hạn hoàn tất"),
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
    )

    class Meta:
        model = HoldAction
        fields = ["scope_lot", "scope_batch", "scope_meal", "scope_note", "assignee", "deadline"]
        labels = {
            "scope_lot": _("Lô nguyên liệu"),
            "scope_batch": _("Mẻ chế biến"),
            "scope_meal": _("Món ăn"),
            "scope_note": _("Mô tả phạm vi"),
            "assignee": _("Người phụ trách"),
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
            raise forms.ValidationError(_("Chỉ chọn một phạm vi: lô, mẻ hoặc món ăn."))
        if not keys and not (data.get("scope_note") or "").strip():
            raise forms.ValidationError(_("Chọn một lô, mẻ hoặc món ăn, hoặc ghi mô tả phạm vi."))
        return data


class HoldConfirmForm(forms.Form):
    evidence_note = forms.CharField(
        required=False,
        label=_("Ghi chú xác nhận"),
        widget=forms.TextInput(
            attrs={
                "placeholder": _("Ghi chú xác nhận"),
                "aria-label": _("Ghi chú xác nhận"),
                "class": "compact",
            }
        ),
    )
    evidence = forms.FileField(
        required=False,
        validators=[validate_upload],
        label=_("Ảnh minh chứng"),
        widget=forms.ClearableFileInput(
            attrs={"class": "compact", "aria-label": _("Ảnh minh chứng")}
        ),
    )

    def clean(self):
        data = super().clean()
        if not (data.get("evidence") or (data.get("evidence_note") or "").strip()):
            raise forms.ValidationError(_("CONFIRMED cần ảnh hoặc xác nhận (photo/ack)."))
        return data


class HoldReleaseForm(forms.Form):
    note = forms.CharField(
        label=_("Ghi chú gỡ lệnh giữ"),
        widget=forms.TextInput(
            attrs={
                "placeholder": _("Ghi chú gỡ lệnh giữ"),
                "aria-label": _("Ghi chú gỡ lệnh giữ"),
                "class": "compact",
            }
        ),
    )


class TransitionForm(forms.Form):
    to_state = forms.ChoiceField(
        label=_("Đến trạng thái"),
        choices=[c for c in IncidentState.choices if c[0] != IncidentState.REPORTED],
        widget=forms.Select(attrs={"id": "f-to"}),
    )
    cause = forms.CharField(
        required=False, label=_("Nguyên nhân"), widget=forms.TextInput(attrs={"id": "f-cause"})
    )
    corrective_list = forms.CharField(
        required=False, label=_("Khắc phục"), widget=forms.TextInput(attrs={"id": "f-corr"})
    )
    lab_note = forms.CharField(
        required=False,
        label=_("Ghi chú lab (tạo minh chứng LAB đính kèm)"),
        widget=forms.TextInput(
            attrs={
                "id": "f-lab",
                "placeholder": _("Chỉ đính kèm tài liệu, không diễn giải kết quả"),
            }
        ),
    )
    false_alarm_reason = forms.CharField(
        required=False, label=_("Lý do báo động giả"), widget=forms.TextInput(attrs={"id": "f-fa"})
    )


class NotificationForm(forms.Form):
    audience = forms.ChoiceField(
        label=_("Đối tượng"), choices=Audience.choices, widget=forms.Select(attrs={"id": "f-aud"})
    )
    subject = forms.CharField(
        required=False,
        max_length=300,
        label=_("Tiêu đề"),
        widget=forms.TextInput(attrs={"id": "f-sub"}),
    )
    body = forms.CharField(
        required=False, label=_("Nội dung"), widget=forms.Textarea(attrs={"id": "f-body"})
    )
    why = forms.CharField(
        required=False, label=_("Vì sao gửi"), widget=forms.TextInput(attrs={"id": "f-why"})
    )
    what_next = forms.CharField(
        required=False, label=_("Việc tiếp theo"), widget=forms.TextInput(attrs={"id": "f-next"})
    )
    by_when = forms.CharField(
        required=False,
        max_length=200,
        label=_("Trước khi nào"),
        widget=forms.TextInput(attrs={"id": "f-when"}),
    )
    evidence_ref = forms.CharField(
        required=False,
        max_length=300,
        label=_("Căn cứ"),
        widget=forms.TextInput(attrs={"id": "f-ev"}),
    )
