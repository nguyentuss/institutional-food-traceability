import json
from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django_otp.plugins.otp_static.models import StaticDevice
from django_otp.plugins.otp_totp.models import TOTPDevice

from kitchentrace.accounts.models import Membership, Organization
from kitchentrace.accounts.services import UserAdminService
from kitchentrace.core.enums import Role
from kitchentrace.core.errors import DomainError
from kitchentrace.evidence.models import AuditEntry
from tests.factories import MembershipFactory


@pytest.fixture
def admin(member):
    return member(Role.ORG_ADMIN)


@pytest.fixture
def service(org, admin):
    return UserAdminService(org=org, actor=admin)


@pytest.mark.django_db
def test_create_user_sets_flag_and_role(service, org):
    user, password = service.create_user(
        username="new_one", role=Role.STOREKEEPER, full_name="Nguyễn An", email="a@example.org"
    )
    assert Membership.objects.get(user=user, org=org).role == Role.STOREKEEPER
    assert user.must_change_password
    assert user.check_password(password)
    assert len(password) >= 16


@pytest.mark.django_db
def test_create_user_refuses_a_used_name(service, member):
    taken = member(Role.KITCHEN_STAFF)
    with pytest.raises(DomainError):
        service.create_user(username=taken.username.upper(), role=Role.KITCHEN_STAFF)


@pytest.mark.django_db
def test_reset_password_removes_devices(service, member):
    user = member(Role.KITCHEN_STAFF)
    TOTPDevice.objects.create(user=user, name="default", confirmed=True)
    StaticDevice.objects.create(user=user, name="backup", confirmed=True)
    old = user.password
    password = service.reset_password(user)
    user.refresh_from_db()
    assert not TOTPDevice.objects.filter(user=user).exists()
    assert not StaticDevice.objects.filter(user=user).exists()
    assert user.must_change_password
    assert user.password != old
    assert user.check_password(password)


@pytest.mark.django_db
def test_update_user_changes_role_and_fields(service, member):
    user = member(Role.KITCHEN_STAFF)
    service.update_user(
        user, role=Role.SITE_MANAGER, is_active=False, full_name="Lê Bình", email="b@example.org"
    )
    user.refresh_from_db()
    assert user.membership.role == Role.SITE_MANAGER
    assert not user.is_active
    assert user.first_name == "Lê Bình"


@pytest.mark.django_db
def test_last_admin_cannot_be_removed(service, admin):
    with pytest.raises(DomainError):
        service.update_user(admin, role=Role.SITE_MANAGER, is_active=True, full_name="", email="")
    with pytest.raises(DomainError):
        service.update_user(admin, role=Role.ORG_ADMIN, is_active=False, full_name="", email="")
    admin.refresh_from_db()
    assert admin.is_active
    assert admin.membership.role == Role.ORG_ADMIN


@pytest.mark.django_db
def test_an_admin_can_step_down_when_another_remains(service, admin, member):
    member(Role.ORG_ADMIN)
    service.update_user(admin, role=Role.SITE_MANAGER, is_active=True, full_name="", email="")
    admin.refresh_from_db()
    assert admin.membership.role == Role.SITE_MANAGER


@pytest.mark.django_db
def test_user_of_another_org_is_refused(service, member, other_org):
    stranger = member(Role.KITCHEN_STAFF, org=other_org)
    with pytest.raises(DomainError):
        service.update_user(stranger, role=Role.ORG_ADMIN, is_active=True, full_name="", email="")
    with pytest.raises(DomainError):
        service.reset_password(stranger)


@pytest.mark.django_db
def test_audit_holds_no_password(service, org, member):
    _, created = service.create_user(username="audited", role=Role.KITCHEN_STAFF)
    user = member(Role.KITCHEN_STAFF)
    service.update_user(user, role=Role.KITCHEN_STAFF, is_active=True, full_name="", email="")
    reset = service.reset_password(user)
    entries = AuditEntry.objects.for_org(org)
    assert sorted(e.action for e in entries) == [
        "user.create",
        "user.reset_password",
        "user.update",
    ]
    dump = json.dumps(
        [[e.action, e.detail, e.object_type, e.object_id, e.entry_hash] for e in entries]
    )
    assert created not in dump
    assert reset not in dump


@pytest.mark.django_db
def test_create_org_admin_command():
    out = StringIO()
    call_command("create_org_admin", org="Bếp Mới", username="first_admin", stdout=out)
    org = Organization.objects.get(name="Bếp Mới")
    user = get_user_model().objects.get(username="first_admin")
    assert Membership.objects.get(user=user).org == org
    assert Membership.objects.get(user=user).role == Role.ORG_ADMIN
    assert user.is_active
    assert user.must_change_password
    assert Organization.objects.count() == 1
    password = out.getvalue().split("shown one time): ")[1].strip()
    assert user.check_password(password)


@pytest.mark.django_db
def test_create_org_admin_command_refuses_a_used_name():
    MembershipFactory(user__username="taken")
    with pytest.raises(CommandError):
        call_command("create_org_admin", org="Bếp Mới", username="taken")
    assert not Organization.objects.filter(name="Bếp Mới").exists()
