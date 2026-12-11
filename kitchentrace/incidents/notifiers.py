"""Notification texts and the delivery channel. No real message leaves the system."""

from typing import Protocol

from kitchentrace.core.enums import Audience, IncidentState
from kitchentrace.incidents.models import Notification
from kitchentrace.incidents.workflow import IncidentWorkflow

DEFAULT_TEXT = ("Thông báo", "")

TEMPLATES = {
    (Audience.INTERNAL, IncidentState.REPORTED): (
        "[Nội bộ] Ghi nhận nghi ngờ",
        "Mô tả sự việc, số ca, bữa ăn chung.",
    ),
    (Audience.SITE, IncidentState.CONTAINED): (
        "[Site] Giữ hàng tạm thời",
        "Danh sách món/lô bị giữ + hạn xử lý.",
    ),
    (Audience.SUPPLIER, IncidentState.CONTAINED): (
        "[NCC] Yêu cầu giữ lô",
        "Mã lô, hóa đơn, yêu cầu xác nhận.",
    ),
    (Audience.AUTHORITY, IncidentState.CONTAINED): (
        "[Báo cáo] Nghi ngờ ATTP",
        "Số ca, bữa ăn, mẫu lưu, phạm vi.",
    ),
    (Audience.GROUP_REPS, IncidentState.CONTAINED): (
        "[Đại diện] Thông báo",
        "Bữa ăn liên quan, hướng dẫn theo dõi.",
    ),
}


def text_for(audience: Audience, state: IncidentState) -> tuple[str, str]:
    return TEMPLATES.get((audience, state), DEFAULT_TEXT)


class Notifier(Protocol):
    def deliver(self, notification: Notification) -> None: ...


class SimulatedNotifier:
    """Records the send only. Sets `simulated_external` for an external audience."""

    def deliver(self, notification: Notification) -> None:
        notification.simulated_external = (
            notification.audience in IncidentWorkflow.EXTERNAL_AUDIENCES
        )
        notification.save(update_fields=["simulated_external"])
