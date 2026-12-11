"""State and kind enums. Each value is stored in the database and each label is shown to users."""

from typing import ClassVar

from django.db import models
from django.utils.translation import gettext_lazy as _


class Role(models.TextChoices):
    KITCHEN_STAFF = "KITCHEN_STAFF", _("Nhân viên bếp")
    STOREKEEPER = "STOREKEEPER", _("Thủ kho")
    SITE_MANAGER = "SITE_MANAGER", _("Quản lý điểm phục vụ")
    FOOD_SERVICE_MANAGER = "FOOD_SERVICE_MANAGER", _("Quản lý suất ăn")
    INCIDENT_MANAGER = "INCIDENT_MANAGER", _("Quản lý sự cố")
    AUTHORITY_READONLY = "AUTHORITY_READONLY", _("Cơ quan (chỉ xem)")
    ORG_ADMIN = "ORG_ADMIN", _("Quản trị tổ chức")


class Provenance(models.TextChoices):
    CONFIRMED = "CONFIRMED", _("Đã xác minh")
    PROBABLE = "PROBABLE", _("Có thể")
    UNCERTAIN = "UNCERTAIN", _("Chưa chắc")
    MISSING = "MISSING", _("Thiếu")
    CONFLICTING = "CONFLICTING", _("Mâu thuẫn")
    OUTDATED = "OUTDATED", _("Cũ")

    @classmethod
    def weakest(cls, *values: "Provenance") -> "Provenance":
        """Order from strong to weak: CONFIRMED, PROBABLE, UNCERTAIN, MISSING, CONFLICTING."""
        order = [cls.CONFIRMED, cls.PROBABLE, cls.UNCERTAIN, cls.MISSING, cls.CONFLICTING]
        ranks = [order.index(cls(v)) for v in values]
        if not ranks:
            raise ValueError("weakest needs at least one value")
        return order[max(ranks)]


class IncidentState(models.TextChoices):
    REPORTED = "REPORTED", _("Đã báo")
    UNDER_INVESTIGATION = "UNDER_INVESTIGATION", _("Điều tra")
    CONTAINED = "CONTAINED", _("Khoanh vùng")
    RESOLVED = "RESOLVED", _("Giải quyết")
    DOCUMENTED = "DOCUMENTED", _("Hồ sơ")
    FALSE_ALARM = "FALSE_ALARM", _("Báo động giả")

    ACTIVE: ClassVar[frozenset["IncidentState"]]  # set after the class body


class HoldState(models.TextChoices):
    PENDING = "PENDING", _("Chờ giao")
    ASSIGNED = "ASSIGNED", _("Đã giao")
    CONFIRMED = "CONFIRMED", _("Đã xác nhận")
    ESCALATED = "ESCALATED", _("Leo thang")
    RESOLVED = "RESOLVED", _("Đã gỡ")

    OPEN: ClassVar[frozenset["HoldState"]]  # set after the class body


class Audience(models.TextChoices):
    INTERNAL = "INTERNAL", _("Nội bộ")
    SITE = "SITE", _("Điểm phục vụ")
    SUPPLIER = "SUPPLIER", _("Nhà cung cấp")
    AUTHORITY = "AUTHORITY", _("Cơ quan")
    GROUP_REPS = "GROUP_REPS", _("Đại diện nhóm ăn")


class EvidenceKind(models.TextChoices):
    DELIVERY = "DELIVERY", _("Phiếu giao")
    PHOTO = "PHOTO", _("Ảnh")
    LAB = "LAB", _("Tài liệu lab")
    AUTHORITY = "AUTHORITY", _("Văn bản cơ quan")
    NOTE = "NOTE", _("Ghi chú")
    VERIFICATION = "VERIFICATION", _("Xác minh")


class LotStatus(models.TextChoices):
    AVAILABLE = "AVAILABLE", _("Sẵn dùng")
    HELD = "HELD", _("Đang giữ")
    USED = "USED", _("Đã dùng")
    DISCARDED = "DISCARDED", _("Đã hủy")


class DeliveryState(models.TextChoices):
    RECEIVED = "RECEIVED", _("Đã nhận")
    DUPLICATE_FLAGGED = "DUPLICATE_FLAGGED", _("Nghi trùng")
    DUPLICATE_DISMISSED = "DUPLICATE_DISMISSED", _("Không trùng")
    DUPLICATE_MERGED = "DUPLICATE_MERGED", _("Đã gộp")


# A member inside a class body is not a member yet, so the helper sets follow the classes.
HoldState.OPEN = frozenset({HoldState.PENDING, HoldState.ASSIGNED, HoldState.ESCALATED})
IncidentState.ACTIVE = frozenset(
    {IncidentState.REPORTED, IncidentState.UNDER_INVESTIGATION, IncidentState.CONTAINED}
)


class ScopeKind(models.TextChoices):
    LOT = "LOT", _("Lô")
    BATCH = "BATCH", _("Mẻ")
    MEAL = "MEAL", _("Món ăn")
    NOTE = "NOTE", _("Ghi chú")
