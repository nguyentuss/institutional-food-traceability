import base64
from typing import Any

import segno
from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.forms import AuthenticationForm
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.http.response import HttpResponseBase
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.decorators import method_decorator
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.safestring import mark_safe
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import never_cache
from django.views.generic import FormView, ListView, View
from django_otp import login as otp_login
from django_otp import user_has_device
from django_otp.plugins.otp_static.models import StaticDevice, StaticToken
from django_otp.plugins.otp_totp.models import TOTPDevice

from kitchentrace.accounts.forms import (
    OtpSetupForm,
    OtpTokenForm,
    UserCreateForm,
    UserUpdateForm,
)
from kitchentrace.accounts.models import User
from kitchentrace.accounts.services import UserAdminService
from kitchentrace.core.enums import Role
from kitchentrace.core.errors import DomainError
from kitchentrace.core.policy import Permission
from kitchentrace.core.views import PolicyRequiredMixin

BACKUP_CODE_COUNT = 8
DEVICE_NAME = "default"
BACKUP_NAME = "backup"


class LoginView(auth_views.LoginView):
    template_name = "accounts/login.html"
    authentication_form = AuthenticationForm


class PasswordChangeView(PolicyRequiredMixin, auth_views.PasswordChangeView):
    permission = None
    readonly_may_write = True
    template_name = "accounts/password_change.html"
    success_url = reverse_lazy("home")

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["forced"] = self.actor.must_change_password
        return context

    def form_valid(self, form: Any) -> HttpResponse:
        form.user.must_change_password = False
        response = super().form_valid(form)
        messages.success(self.request, _("Đã đổi mật khẩu."))
        return response


def _safe_next(request: HttpRequest) -> str:
    target = request.GET.get("next", "")
    allowed = url_has_allowed_host_and_scheme(target, {request.get_host()}, request.is_secure())
    return target if allowed else reverse("home")


@method_decorator(never_cache, name="dispatch")
class OtpSetupView(PolicyRequiredMixin, FormView):
    permission = None
    readonly_may_write = True
    form_class = OtpSetupForm
    template_name = "accounts/otp_setup.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        if request.user.is_authenticated and user_has_device(request.user):
            if request.user.is_verified():
                messages.info(request, _("Xác thực hai bước đã được bật."))
                return redirect("home")
            return redirect("otp_verify")
        return super().dispatch(request, *args, **kwargs)

    def _devices(self) -> tuple[Any, Any]:
        user = self.request.user
        device = TOTPDevice.objects.filter(user=user, confirmed=False).first()
        if device is None:
            device = TOTPDevice.objects.create(user=user, name=DEVICE_NAME, confirmed=False)
        backup = StaticDevice.objects.filter(user=user, confirmed=False).first()
        # A new page load shows new codes. A failed code keeps the codes on screen.
        fresh = self.request.method == "GET" or backup is None
        if fresh:
            StaticDevice.objects.filter(user=user, confirmed=False).delete()
            backup = StaticDevice.objects.create(user=user, name=BACKUP_NAME, confirmed=False)
            for __ in range(BACKUP_CODE_COUNT):
                backup.token_set.create(token=StaticToken.random_token())
        return device, backup

    def get_form_kwargs(self) -> dict[str, Any]:
        self.device, self.backup = self._devices()
        return {**super().get_form_kwargs(), "device": self.device}

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        qr = segno.make(self.device.config_url, error="m")
        context["qr_svg"] = mark_safe(_svg(qr))  # noqa: S308
        context["key"] = base64.b32encode(self.device.bin_key).decode()
        context["backup_codes"] = list(self.backup.token_set.values_list("token", flat=True))
        return context

    def form_valid(self, form: Any) -> HttpResponse:
        self.device.confirmed = True
        self.device.save()
        self.backup.confirmed = True
        self.backup.save()
        otp_login(self.request, self.device)
        messages.success(self.request, _("Đã bật xác thực hai bước."))
        return redirect("home")


def _svg(qr: segno.QRCode) -> str:
    return qr.svg_inline(
        scale=5, dark="#1f2933", border=2, title=str(_("Mã QR để thêm khóa vào ứng dụng"))
    )


@method_decorator(never_cache, name="dispatch")
class OtpVerifyView(PolicyRequiredMixin, FormView):
    permission = None
    readonly_may_write = True
    form_class = OtpTokenForm
    template_name = "accounts/otp_verify.html"

    def get_form_kwargs(self) -> dict[str, Any]:
        return {**super().get_form_kwargs(), "user": self.request.user}

    def form_valid(self, form: Any) -> HttpResponse:
        otp_login(self.request, form.device)
        return redirect(_safe_next(self.request))


class UserListView(PolicyRequiredMixin, ListView):
    permission = Permission.USER_MANAGE
    template_name = "accounts/user_list.html"
    context_object_name = "users"

    def get_queryset(self) -> QuerySet[Any]:
        return (
            User.objects.filter(membership__org=self.org)
            .select_related("membership")
            .order_by("username")
        )


def _show_temporary_password(
    request: HttpRequest, user: User, password: str, *, created: bool
) -> HttpResponse:
    """The only response that holds the password. The browser keeps no copy."""
    response = render(
        request,
        "accounts/user_created.html",
        {"account": user, "password": password, "created": created},
    )
    response["Cache-Control"] = "no-store"
    return response


class UserCreateView(PolicyRequiredMixin, FormView):
    permission = Permission.USER_MANAGE
    form_class = UserCreateForm
    template_name = "accounts/user_form.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        return {**super().get_context_data(**kwargs), "editing": None}

    def form_valid(self, form: Any) -> HttpResponse:
        service = UserAdminService(org=self.org, actor=self.actor)
        try:
            user, password = service.create_user(
                username=form.cleaned_data["username"],
                role=Role(form.cleaned_data["role"]),
                full_name=form.cleaned_data["full_name"],
                email=form.cleaned_data["email"],
            )
        except DomainError as error:
            form.add_error(None, str(error))
            return self.form_invalid(form)
        return _show_temporary_password(self.request, user, password, created=True)


class UserUpdateView(PolicyRequiredMixin, FormView):
    permission = Permission.USER_MANAGE
    form_class = UserUpdateForm
    template_name = "accounts/user_form.html"

    def setup(self, request: HttpRequest, *args: Any, **kwargs: Any) -> None:
        super().setup(request, *args, **kwargs)
        self.account: User | None = None

    def _account(self) -> User:
        if self.account is None:
            self.account = get_object_or_404(
                User.objects.filter(membership__org=self.org).select_related("membership"),
                pk=self.kwargs["pk"],
            )
        return self.account

    def get_initial(self) -> dict[str, Any]:
        account = self._account()
        return {
            "full_name": account.first_name,
            "email": account.email,
            "role": account.membership.role,
            "is_active": account.is_active,
        }

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        return {**super().get_context_data(**kwargs), "editing": self._account()}

    def form_valid(self, form: Any) -> HttpResponse:
        service = UserAdminService(org=self.org, actor=self.actor)
        try:
            service.update_user(
                self._account(),
                role=Role(form.cleaned_data["role"]),
                is_active=form.cleaned_data["is_active"],
                full_name=form.cleaned_data["full_name"],
                email=form.cleaned_data["email"],
            )
        except DomainError as error:
            form.add_error(None, str(error))
            return self.form_invalid(form)
        messages.success(self.request, _("Đã lưu người dùng."))
        return redirect("user_list")


class UserPasswordResetView(PolicyRequiredMixin, View):
    permission = Permission.USER_MANAGE
    http_method_names = ["post"]

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        account = get_object_or_404(User.objects.filter(membership__org=self.org), pk=pk)
        password = UserAdminService(org=self.org, actor=self.actor).reset_password(account)
        return _show_temporary_password(request, account, password, created=False)
