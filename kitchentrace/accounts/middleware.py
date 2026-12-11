import time
from collections.abc import Callable, Iterable
from typing import Any, cast

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout
from django.http import HttpRequest
from django.http.response import HttpResponseBase
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.http import urlencode
from django.utils.translation import gettext_lazy as _
from django_otp import user_has_device

from kitchentrace.accounts.models import Membership

LAST_SEEN_WRITE_SECONDS = 60


class MembershipMiddleware:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponseBase]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponseBase:
        # The two attributes are the contract with the views and the context processor.
        target = cast(Any, request)
        target.membership = None
        target.org = None
        if request.user.is_authenticated:
            m = Membership.objects.filter(user=request.user).select_related("org").first()
            if m:
                target.membership = m
                target.org = m.org
        return self.get_response(request)


class SessionLimitMiddleware:
    """Ends a session after the idle limit, or after the session limit from the login."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponseBase]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponseBase:
        if request.user.is_authenticated:
            now = time.time()
            session = request.session
            login_at = session.setdefault("kt_login_at", now)
            last_seen = session.get("kt_last_seen", now)
            idle = now - last_seen > settings.KT_SESSION_IDLE_SECONDS
            too_old = now - login_at > settings.KT_SESSION_MAX_SECONDS
            if idle or too_old:
                logout(request)
                messages.info(request, _("Phiên làm việc đã hết hạn. Hãy đăng nhập lại."))
                return redirect(settings.LOGIN_URL)
            if now - last_seen >= LAST_SEEN_WRITE_SECONDS or "kt_last_seen" not in session:
                session["kt_last_seen"] = now
        return self.get_response(request)


def _is_static(request: HttpRequest) -> bool:
    return request.path.startswith("/" + settings.STATIC_URL.lstrip("/"))


def _is_exempt(request: HttpRequest, names: Iterable[str]) -> bool:
    return _is_static(request) or request.path in {reverse(name) for name in names}


class PasswordChangeRequiredMiddleware:
    """Sends a user with a temporary password to the password page."""

    allowed = ("password_change", "logout")

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponseBase]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponseBase:
        user = request.user
        if (
            user.is_authenticated
            and user.must_change_password
            and not _is_exempt(request, self.allowed)
        ):
            return redirect("password_change")
        return self.get_response(request)


class OtpRequiredMiddleware:
    """Asks for a one-time code, or for the setup of a device, before any other page."""

    allowed = ("otp_verify", "otp_setup", "password_change", "logout")

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponseBase]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponseBase:
        user = request.user
        if (
            user.is_authenticated
            and not user.is_verified()
            and not _is_exempt(request, self.allowed)
        ):
            if user_has_device(user):
                url = reverse("otp_verify")
                if request.method == "GET":
                    url += "?" + urlencode({"next": request.get_full_path()})
                return redirect(url)
            membership = getattr(request, "membership", None)
            if membership and membership.role in settings.KT_OTP_REQUIRED_ROLES:
                return redirect("otp_setup")
        return self.get_response(request)
