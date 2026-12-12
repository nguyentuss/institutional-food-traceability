import os
from typing import Any, cast

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models.fields.files import FieldFile
from django.http import FileResponse, Http404, HttpRequest, HttpResponse, HttpResponseServerError
from django.http.response import HttpResponseBase
from django.shortcuts import render
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.views.generic import TemplateView, View

from kitchentrace.accounts.models import Organization, User
from kitchentrace.core.enums import IncidentState, Role
from kitchentrace.core.policy import POLICY, Permission
from kitchentrace.evidence.storage import CONTENT_TYPES

SAFE_METHODS = ("GET", "HEAD", "OPTIONS", "TRACE")


class PolicyRequiredMixin(LoginRequiredMixin):
    request: HttpRequest
    org: Organization  # set by `dispatch` for a user with a membership
    role: Role  # set by `dispatch` for a user with a membership
    permission: Permission | None  # needed for each method. None means that a login is sufficient
    write_permission: Permission | None = None  # needed for unsafe methods in place of `permission`
    allow_anonymous = False
    readonly_may_write = False  # True for a page where each user changes own account

    @property
    def actor(self) -> User:
        """The signed-in user. `dispatch` has refused an anonymous user before a method reads this."""
        return cast(User, self.request.user)

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        if not request.user.is_authenticated:
            if self.allow_anonymous:
                return View.dispatch(cast(View, self), request, *args, **kwargs)
            return self.handle_no_permission()
        membership = getattr(request, "membership", None)
        if membership is None:
            raise PermissionDenied("Tài khoản chưa thuộc tổ chức nào.")
        unsafe = request.method not in SAFE_METHODS
        needed = (self.write_permission if unsafe else None) or self.permission
        if unsafe and membership.role == Role.AUTHORITY_READONLY and not self.readonly_may_write:
            raise PermissionDenied(needed.value if needed else "")
        if needed is not None and not POLICY.allows(membership.role, needed):
            raise PermissionDenied(needed.value)
        self.org = membership.org
        self.role = Role(membership.role)
        return super().dispatch(request, *args, **kwargs)


class OrgFormMixin:
    """Gives the organization to a form that has a choice of tenant rows."""

    org: Organization

    def get_form_kwargs(self) -> dict[str, Any]:
        # The view class puts a `FormMixin` after this mixin, and that class owns the method.
        base: dict[str, Any] = super().get_form_kwargs()  # type: ignore[misc]  # mixin order
        return {**base, "org": self.org}


def private_file_response(field_file: FieldFile, *, filename: str = "") -> FileResponse:
    """Streams a stored upload. The caller has loaded the row with `for_org`."""
    name = field_file.name
    if not field_file or not name:
        raise Http404("Không có tệp.")
    extension = os.path.splitext(name)[1].lower()
    try:
        handle = field_file.storage.open(name, "rb")
    except FileNotFoundError as error:
        raise Http404("Không tìm thấy tệp.") from error
    response = FileResponse(
        handle,
        content_type=CONTENT_TYPES.get(extension, "application/octet-stream"),
        as_attachment=extension not in CONTENT_TYPES,
        filename=filename or os.path.basename(name),
    )
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response


CAPTURE_CREATE = (
    Permission.RECEIVING_CREATE,
    Permission.BATCH_CREATE,
    Permission.SESSION_CREATE,
    Permission.SAMPLE_CREATE,
)


def home_variant(role: Role | str) -> str:
    """`capture` for a role that records work in the kitchen, `oversight` for the other roles."""
    allowed = POLICY.permissions_for(Role(role))
    if Permission.INCIDENT_TRANSITION in allowed:
        return "oversight"
    return "capture" if allowed.intersection(CAPTURE_CREATE) else "oversight"


class HomeView(PolicyRequiredMixin, TemplateView):
    permission = None
    allow_anonymous = True
    template_name = "home.html"

    def get_template_names(self) -> list[str]:
        if not self.request.user.is_authenticated:
            return [self.template_name]
        return [f"home_{home_variant(self.role)}.html"]

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["authed"] = self.request.user.is_authenticated
        if not self.request.user.is_authenticated:
            return context
        if home_variant(self.role) == "capture":
            context.update(self.capture_context())
        else:
            context.update(self.oversight_context())
        return context

    def capture_context(self) -> dict[str, Any]:
        from kitchentrace.evidence.models import AuditEntry
        from kitchentrace.operations.models import (
            Delivery,
            PreparationBatch,
            RetainedSample,
            ServingSession,
        )

        org, today = self.org, timezone.localdate()
        return {
            "today_deliveries": Delivery.objects.for_org(org)
            .filter(received_at__date=today)
            .count(),
            "today_batches": PreparationBatch.objects.for_org(org)
            .filter(started_at__date=today)
            .count(),
            "today_sessions": ServingSession.objects.for_org(org).filter(date=today).count(),
            "today_samples": RetainedSample.objects.for_org(org)
            .filter(taken_at__date=today)
            .count(),
            "own_records": list(
                AuditEntry.objects.for_org(org)
                .filter(actor=self.actor)
                .order_by("-timestamp", "-pk")[:5]
            ),
        }

    def oversight_context(self) -> dict[str, Any]:
        from kitchentrace.evidence.models import AuditEntry
        from kitchentrace.incidents.models import HoldAction, Incident
        from kitchentrace.operations.queries import ExceptionQueue

        org = self.org
        counts = ExceptionQueue(org).counts()
        exc = {
            _("Lô thiếu mã"): counts["lots_without_code"],
            _("Mẫu chưa liên kết"): counts["unlinked_samples"],
            _("Xung đột số lượng"): counts["open_conflicts"],
            _("Trùng phiếu"): counts["flagged_duplicates"],
            _("Lệch headcount"): counts["headcount_mismatches"],
            _("Nhập trễ"): counts["late_batches"],
            _("Món chưa có mẻ"): counts["meals_without_batch"],
        }
        return {
            "incidents": Incident.objects.for_org(org)
            .filter(state__in=IncidentState.ACTIVE)
            .order_by("-reported_at")[:5],
            "overdue_holds": list(
                HoldAction.objects.for_org(org)
                .overdue(timezone.now())
                .select_related("scope_lot", "scope_batch", "scope_meal")[:50]
            ),
            "open_holds": HoldAction.objects.for_org(org).open().count(),
            "exc": exc,
            "exc_total": sum(exc.values()),
            "recent": AuditEntry.objects.for_org(org).order_by("-timestamp")[:8],
        }


def permission_denied(request: HttpRequest, exception: Exception | None = None) -> HttpResponse:
    """The 403 page. A permission name in the message of the exception shows as one sentence."""
    try:
        missing = Permission(str(exception)) if exception else None
    except ValueError:
        missing = None
    role = getattr(getattr(request, "membership", None), "role", "")
    return render(request, "403.html", {"role": role, "missing": missing}, status=403)


def page_not_found(request: HttpRequest, exception: Exception | None = None) -> HttpResponse:
    return render(request, "404.html", {}, status=404)


def bad_request(request: HttpRequest, exception: Exception | None = None) -> HttpResponse:
    return render(request, "400.html", {}, status=400)


def server_error(request: HttpRequest) -> HttpResponse:
    """The 500 page. It uses no context, because the failure can come from the context."""
    return HttpResponseServerError(render_to_string("500.html"))


def csrf_failure(request: HttpRequest, reason: str = "") -> HttpResponse:
    return render(request, "403_csrf.html", {}, status=403)
