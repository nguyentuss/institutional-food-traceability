"""The ten guards of the incident workflow. Each returns the unmet requirements of one rule."""

from django.utils.translation import gettext_lazy as _

from kitchentrace.core.enums import EvidenceKind
from kitchentrace.evidence.models import EvidenceItem
from kitchentrace.incidents.models import Incident
from kitchentrace.incidents.workflow import Requirement


class CaseCountKnown:
    def unmet(self, incident: Incident) -> list[Requirement]:
        if incident.case_count:
            return []
        return [Requirement("case_count", _("Cần ghi số ca (lớn hơn 0)."))]


class CommonMealsKnown:
    def unmet(self, incident: Incident) -> list[Requirement]:
        if incident.common_meals.exists() or incident.common_meals_note:
            return []
        return [
            Requirement("common_meals", _("Cần chọn món ăn chung hoặc ghi chú về món ăn chung."))
        ]


class SampleStatusRecorded:
    def unmet(self, incident: Incident) -> list[Requirement]:
        if incident.sample_status:
            return []
        return [
            Requirement("sample_status", _("Cần ghi tình trạng mẫu lưu (kể cả khi không còn mẫu)."))
        ]


class FalseAlarmReasonGiven:
    def unmet(self, incident: Incident) -> list[Requirement]:
        if incident.false_alarm_reason:
            return []
        return [Requirement("false_alarm_reason", _("Cần ghi lý do báo động giả."))]


class HasHold:
    def unmet(self, incident: Incident) -> list[Requirement]:
        if incident.holds.exists():
            return []
        return [Requirement("has_hold", _("Cần ít nhất một lệnh giữ để khoanh vùng."))]


class CauseRecorded:
    def unmet(self, incident: Incident) -> list[Requirement]:
        if incident.cause:
            return []
        return [Requirement("cause", _("Cần ghi nguyên nhân."))]


class CorrectiveActionsRecorded:
    def unmet(self, incident: Incident) -> list[Requirement]:
        if incident.corrective_list:
            return []
        return [Requirement("corrective_list", _("Cần ghi các việc khắc phục."))]


class LabEvidenceAttached:
    def unmet(self, incident: Incident) -> list[Requirement]:
        if EvidenceItem.objects.filter(
            org=incident.org, incident=incident, kind=EvidenceKind.LAB
        ).exists():
            return []
        return [Requirement("lab_evidence", _("Cần đính kèm tài liệu lab."))]


class HasEvidence:
    def unmet(self, incident: Incident) -> list[Requirement]:
        if EvidenceItem.objects.filter(org=incident.org, incident=incident).exists():
            return []
        return [Requirement("has_evidence", _("Cần ít nhất một minh chứng gắn với sự cố."))]


class HasNotification:
    def unmet(self, incident: Incident) -> list[Requirement]:
        if incident.notifications.exists():
            return []
        return [Requirement("has_notification", _("Cần ít nhất một thông báo đã gửi."))]
