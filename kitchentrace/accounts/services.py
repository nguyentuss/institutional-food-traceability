import secrets

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils.translation import gettext_lazy as _
from django_otp import devices_for_user

from kitchentrace.accounts.models import Membership, Organization, User
from kitchentrace.core.enums import Role
from kitchentrace.core.errors import DomainError
from kitchentrace.core.services import TenantService


def _new_temporary_password() -> str:
    return secrets.token_urlsafe(12)


class UserAdminService(TenantService):
    """Creates and changes the users of one organization."""

    def _membership_of(self, user: User) -> Membership:
        membership = Membership.objects.filter(user=user, org=self.org).first()
        if membership is None:
            raise DomainError(_("Người dùng không thuộc tổ chức này."))
        return membership

    def create_user(
        self, *, username: str, role: Role, full_name: str = "", email: str = ""
    ) -> tuple[User, str]:
        """Returns the user and a temporary password. Sets must_change_password."""
        model = get_user_model()
        if model.objects.filter(username__iexact=username).exists():
            raise DomainError(_("Tên đăng nhập đã được dùng."))
        password = _new_temporary_password()
        with transaction.atomic():
            user = model.objects.create_user(
                username=username,
                email=email,
                password=password,
                first_name=full_name,
                must_change_password=True,
            )
            Membership.objects.create(user=user, org=self.org, role=role)
            self.audit.record("user.create", user, detail=f"role={role}")
        return user, password

    def update_user(
        self, user: User, *, role: Role, is_active: bool, full_name: str, email: str
    ) -> User:
        membership = self._membership_of(user)
        with transaction.atomic():
            # The lock makes the check of the last admin and the change one step.
            Organization.objects.select_for_update().get(pk=self.org.pk)
            leaves_admin = membership.role == Role.ORG_ADMIN and user.is_active
            if leaves_admin and (role != Role.ORG_ADMIN or not is_active):
                others = (
                    Membership.objects.filter(
                        org=self.org, role=Role.ORG_ADMIN, user__is_active=True
                    )
                    .exclude(user=user)
                    .exists()
                )
                if not others:
                    raise DomainError(
                        _("Tổ chức phải còn ít nhất một quản trị viên đang hoạt động.")
                    )
            membership.role = role
            membership.save()
            user.is_active = is_active
            user.first_name = full_name
            user.email = email
            user.save()
            self.audit.record("user.update", user, detail=f"role={role} active={is_active}")
        return user

    def reset_password(self, user: User) -> str:
        """Sets a new temporary password and must_change_password. Removes each second factor device of the user."""
        self._membership_of(user)
        password = _new_temporary_password()
        with transaction.atomic():
            for device in list(devices_for_user(user, confirmed=None)):
                device.delete()
            user.set_password(password)
            user.must_change_password = True
            user.save()
            self.audit.record("user.reset_password", user)
        return password
