"""The ten guards of the incident workflow. Each returns the unmet requirements of one rule."""

from collections.abc import Callable

from django.db.models import Exists, OuterRef, QuerySet
from django.utils.translation import gettext_lazy as _

from kitchentrace.core.enums import EvidenceKind, HoldState
from kitchentrace.evidence.models import EvidenceItem
from kitchentrace.incidents.models import Incident
from kitchentrace.incidents.workflow import Requirement


def with_guard_facts(incidents: QuerySet[Incident]) -> QuerySet[Incident]:
    """Adds the three facts that the guards read, so that a page which shows many guards saves queries."""
    evidence = EvidenceItem.objects.filter(incident_id=OuterRef("pk"), org_id=OuterRef("org_id"))
    meals = Incident.common_meals.through.objects.filter(incident_id=OuterRef("pk"))
    return incidents.annotate(
        has_common_meals=Exists(meals),
        has_evidence=Exists(evidence),
        has_lab_evidence=Exists(evidence.filter(kind=EvidenceKind.LAB)),
    )


def _fact(incident: Incident, name: str, query: Callable[[], bool]) -> bool:
    """The annotation of `with_guard_facts` when the incident has it, and the query when not."""
    known = getattr(incident, name, None)
    return query() if known is None else known


class CaseCountKnown:
    def unmet(self, incident: Incident) -> list[Requirement]:
        if incident.case_count:
            return []
        return [Requirement("case_count", _("Cần ghi số ca (lớn hơn 0)."))]


class CommonMealsKnown:
    def unmet(self, incident: Incident) -> list[Requirement]:
        meals = _fact(incident, "has_common_meals", incident.common_meals.exists)
        if meals or incident.common_meals_note:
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
        if incident.holds.exclude(state=HoldState.RESOLVED).exists():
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
        lab = EvidenceItem.objects.filter(
            org_id=incident.org_id, incident=incident, kind=EvidenceKind.LAB
        )
        if _fact(incident, "has_lab_evidence", lab.exists):
            return []
        return [Requirement("lab_evidence", _("Cần đính kèm tài liệu lab."))]


class HasEvidence:
    def unmet(self, incident: Incident) -> list[Requirement]:
        items = EvidenceItem.objects.filter(org_id=incident.org_id, incident=incident)
        if _fact(incident, "has_evidence", items.exists):
            return []
        return [Requirement("has_evidence", _("Cần ít nhất một minh chứng gắn với sự cố."))]


class HasNotification:
    def unmet(self, incident: Incident) -> list[Requirement]:
        if incident.notifications.exists():
            return []
        return [Requirement("has_notification", _("Cần ít nhất một thông báo đã gửi."))]
