from collections.abc import Iterable
from datetime import date, timedelta
from typing import Any

from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from kitchentrace.accounts.models import Organization
from kitchentrace.core.enums import Audience, IncidentState
from kitchentrace.core.forms import TenantFormMixin
from kitchentrace.core.policy import POLICY, Permission
from kitchentrace.evidence.storage import validate_upload
from kitchentrace.incidents.models import HoldAction, Incident
from kitchentrace.incidents.workflow import IncidentWorkflow
from kitchentrace.operations.models import Lot, Meal, ServingSession
from kitchentrace.operations.queries import lot_options

SCOPE_KEYS = ("scope_lot", "scope_batch", "scope_meal")
RECENT_DAYS = 3
CHOICE_LIMIT = 60


def _digits(values: Iterable[Any] | None) -> set[int]:
    return {int(value) for value in (values or ()) if str(value).isdigit()}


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

    session_date = forms.DateField(
        required=False,
        label=_("Ngày của buổi ăn"),
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        help_text=_("Để trống để xem các buổi 3 ngày gần nhất."),
    )

    def __init__(self, *args: Any, org: Organization, **kwargs: Any) -> None:
        super().__init__(*args, org=org, **kwargs)
        self.instance.org = org
        self.fields["session_date"].widget.attrs.update(
            {
                "hx-get": reverse("incident_new"),
                "hx-trigger": "change",
                "hx-target": "#session-choices",
                "hx-select": "#session-choices",
                "hx-swap": "outerHTML",
                "hx-include": (
                    "#session-choices input:checked, "
                    "#meal-choices input:checked, "
                    "#lot-options input:checked"
                ),
            }
        )

    def _chosen(self, name: str) -> set[int]:
        return _digits(self[name].value())

    def lot_choices(self) -> list[Lot]:
        return lot_options(self.org, selected=self._chosen("suspect_lots"), allow_held=True)

    def _day(self) -> date | None:
        try:
            return self.fields["session_date"].to_python(self["session_date"].value())
        except ValidationError:
            return None

    def session_choices(self) -> list[ServingSession]:
        """The sessions of one day, or of the last three days. A chosen session always shows."""
        chosen = self._chosen("common_sessions")
        day = self._day()
        since = timezone.localdate() - timedelta(days=RECENT_DAYS - 1)
        wanted = Q(date=day) if day else Q(date__gte=since)
        sessions = list(
            self.fields["common_sessions"]
            .queryset.select_related("location")
            .filter(wanted | Q(pk__in=chosen))
            .order_by("-date", "-pk")[:CHOICE_LIMIT]
        )
        for session in sessions:
            session.is_selected = session.pk in chosen
        return sessions

    def meal_choices(self) -> list[Meal]:
        """The meals of the chosen sessions. Without a session, the meals of the last three days."""
        chosen = self._chosen("common_meals")
        sessions = self._chosen("common_sessions")
        since = timezone.localdate() - timedelta(days=RECENT_DAYS - 1)
        wanted = Q(sessions__in=sessions) if sessions else Q(date__gte=since)
        meals = list(
            self.fields["common_meals"]
            .queryset.filter(wanted | Q(pk__in=chosen))
            .distinct()
            .order_by("-date", "name")[:CHOICE_LIMIT]
        )
        for meal in meals:
            meal.is_selected = meal.pk in chosen
        return meals


def _limit_assignees(field: Any) -> None:
    roles = POLICY.roles_for(Permission.HOLD_CONFIRM)
    field.queryset = field.queryset.filter(membership__role__in=roles).order_by("username")


class HoldBulkForm(TenantFormMixin, forms.Form):
    """One assignee and one deadline for each hold of the scope."""

    assignee = forms.ModelChoiceField(
        get_user_model().objects.all(), required=False, label=_("Người phụ trách")
    )
    deadline = forms.DateTimeField(
        required=False,
        label=_("Hạn hoàn tất"),
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
    )

    def __init__(self, *args: Any, org: Organization, **kwargs: Any) -> None:
        super().__init__(*args, org=org, **kwargs)
        _limit_assignees(self.fields["assignee"])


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

    def __init__(self, *args: Any, org: Organization, **kwargs: Any) -> None:
        super().__init__(*args, org=org, **kwargs)
        self.instance.org = org
        _limit_assignees(self.fields["assignee"])

    def _get_validation_exclusions(self) -> set[str]:
        # `clean()` owns the two scope rules, so the model constraints must not repeat them.
        base: set[str] = super()._get_validation_exclusions()  # type: ignore[misc]  # not in the stubs
        return base | set(SCOPE_KEYS) | {"scope_note"}

    def clean(self) -> dict[str, Any]:
        data = super().clean() or {}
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

    def clean(self) -> dict[str, Any]:
        data = super().clean() or {}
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


class AudienceSelect(forms.RadioSelect):
    """Radio buttons where a blocked audience is disabled."""

    blocked: dict[str, str] = {}

    def create_option(self, name: str, value: Any, *args: Any, **kwargs: Any) -> dict[str, Any]:
        option = super().create_option(name, value, *args, **kwargs)
        if str(value) in self.blocked:
            option["attrs"]["disabled"] = True
        return option


class NotificationForm(forms.Form):
    audience = forms.ChoiceField(
        label=_("Đối tượng"), choices=Audience.choices, widget=AudienceSelect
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

    def __init__(self, *args: Any, incident: Incident | None = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.blocked: dict[str, str] = {}
        widget = self.fields["audience"].widget
        if incident is not None:
            workflow = IncidentWorkflow(incident)
            for audience in Audience.values:
                reasons = workflow.notify_blockers(Audience(audience))
                if reasons:
                    self.blocked[audience] = " ".join(str(r) for r in reasons)
            widget.attrs.update(
                {
                    "hx-get": reverse("incident_notify", kwargs={"pk": incident.pk}),
                    "hx-trigger": "change",
                    "hx-target": "#notify-text",
                    "hx-select": "#notify-text",
                    "hx-swap": "outerHTML",
                }
            )
        widget.blocked = dict(self.blocked)

    def audience_choices(self) -> list[tuple[Any, str]]:
        """Each radio button of the audience with its gate reason, or an empty text."""
        return [(radio, self.blocked.get(radio.data["value"], "")) for radio in self["audience"]]
