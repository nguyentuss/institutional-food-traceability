import pytest
from django.contrib.auth import get_user_model

from kitchentrace.accounts.services import UserAdminService
from kitchentrace.core.enums import Role
from kitchentrace.settings import base


@pytest.mark.django_db
def test_new_password_uses_argon2(settings, org, member):
    settings.PASSWORD_HASHERS = base.PASSWORD_HASHERS
    admin = member(Role.ORG_ADMIN)
    user, _ = UserAdminService(org=org, actor=admin).create_user(
        username="new_user", role=Role.STOREKEEPER
    )
    assert get_user_model().objects.get(pk=user.pk).password.startswith("argon2")
