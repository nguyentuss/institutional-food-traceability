from typing import Any

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.db import transaction
from django.utils.translation import gettext_lazy as _
from django_otp import devices_for_user

from kitchentrace.accounts.models import User
from kitchentrace.core.enums import Role


class UserCreateForm(forms.Form):
    username = forms.CharField(
        label=_("Tên đăng nhập"), max_length=150, validators=[UnicodeUsernameValidator()]
    )
    full_name = forms.CharField(label=_("Họ và tên"), max_length=150, required=False)
    email = forms.EmailField(label="Email", required=False)
    role = forms.ChoiceField(label=_("Vai trò"), choices=Role.choices)

    def clean_username(self) -> Any:
        username = self.cleaned_data["username"]
        if get_user_model().objects.filter(username__iexact=username).exists():
            raise forms.ValidationError(_("Tên đăng nhập đã được dùng."))
        return username


class UserUpdateForm(forms.Form):
    full_name = forms.CharField(label=_("Họ và tên"), max_length=150, required=False)
    email = forms.EmailField(label="Email", required=False)
    role = forms.ChoiceField(label=_("Vai trò"), choices=Role.choices)
    is_active = forms.BooleanField(label=_("Đang hoạt động"), required=False)


class OtpTokenForm(forms.Form):
    """A code of the authenticator app, or one backup code."""

    token = forms.CharField(label=_("Mã xác thực hoặc mã dự phòng"), max_length=16)

    def __init__(self, *args: Any, user: User, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.user = user
        self.device: Any = None

    def clean_token(self) -> Any:
        token = self.cleaned_data["token"].replace(" ", "")
        self.device = None
        with transaction.atomic():
            for device in devices_for_user(self.user, for_verify=True):
                if device.verify_token(token):
                    self.device = device
                    break
        if self.device is None:
            raise forms.ValidationError(_("Mã không đúng hoặc đã dùng."))
        return token


class OtpSetupForm(forms.Form):
    """The first code of the new device. A right code proves that the app holds the key."""

    token = forms.CharField(label=_("Mã 6 chữ số từ ứng dụng"), max_length=8)

    def __init__(self, *args: Any, device: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.device = device

    def clean_token(self) -> Any:
        token = self.cleaned_data["token"].replace(" ", "")
        if not token.isdigit() or not self.device.verify_token(token):
            raise forms.ValidationError(_("Mã không đúng. Hãy nhập mã hiện tại của ứng dụng."))
        return token
