from functools import wraps

from django.http import HttpResponseForbidden
from django.shortcuts import redirect

from kitchentrace.accounts.permissions import can, is_readonly


def require(action):
    def deco(view):
        @wraps(view)
        def inner(request, *a, **kw):
            if not request.user.is_authenticated:
                from django.conf import settings

                return redirect(f"{settings.LOGIN_URL}?next={request.path}")
            m = getattr(request, "membership", None)
            if m is None:
                return HttpResponseForbidden("No organization membership (liên hệ quản trị).")
            if is_readonly(m.role) and request.method == "POST":
                return HttpResponseForbidden("Read-only role: no mutations.")
            if not can(m.role, action):
                return HttpResponseForbidden(f"Role {m.role} not allowed for {action}.")
            return view(request, *a, **kw)

        return inner

    return deco
