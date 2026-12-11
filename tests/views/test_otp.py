import time
from datetime import timedelta

import pytest
import time_machine
from django.urls import reverse
from django.utils import timezone
from django_otp.oath import TOTP
from django_otp.plugins.otp_static.models import StaticDevice
from django_otp.plugins.otp_totp.models import TOTPDevice

from kitchentrace.core.enums import Role

PASSWORD = "TestPass123!"


@pytest.fixture(autouse=True)
def admin_needs_otp(settings):
    settings.KT_OTP_REQUIRED_ROLES = ["ORG_ADMIN"]


def code_of(device) -> str:
    totp = TOTP(device.bin_key, device.step, device.t0, device.digits, device.drift)
    totp.time = time.time()
    return str(totp.token()).zfill(device.digits)


def confirmed_device(user):
    return TOTPDevice.objects.create(user=user, name="default", confirmed=True)


@pytest.mark.django_db
def test_admin_needs_second_factor_setup(member, client_for):
    client = client_for(member(Role.ORG_ADMIN))
    for url in ("/", "/receiving/", reverse("user_list")):
        response = client.get(url)
        assert response.status_code == 302
        assert response.url == reverse("otp_setup")
    assert client.get(reverse("otp_setup")).status_code == 200


@pytest.mark.django_db
def test_setup_shows_qr_key_and_eight_backup_codes(member, client_for):
    user = member(Role.ORG_ADMIN)
    response = client_for(user).get(reverse("otp_setup"))
    html = response.content.decode()
    assert "<svg" in html
    assert len(response.context["backup_codes"]) == 8
    assert response.context["key"] in html


@pytest.mark.django_db
def test_setup_needs_a_valid_code(member, client_for):
    user = member(Role.ORG_ADMIN)
    client = client_for(user)
    client.get(reverse("otp_setup"))
    response = client.post(reverse("otp_setup"), {"token": "000000"})
    assert response.status_code == 200
    assert response.context["form"].errors["token"]
    assert not TOTPDevice.objects.get(user=user).confirmed
    assert client.get("/").status_code == 302


@pytest.mark.django_db
def test_setup_with_a_right_code_opens_the_application(member, client_for):
    user = member(Role.ORG_ADMIN)
    client = client_for(user)
    client.get(reverse("otp_setup"))
    shown = StaticDevice.objects.get(user=user).token_set.count()
    response = client.post(
        reverse("otp_setup"), {"token": code_of(TOTPDevice.objects.get(user=user))}
    )
    assert response.status_code == 302
    assert shown == 8
    assert TOTPDevice.objects.get(user=user).confirmed
    assert StaticDevice.objects.get(user=user).confirmed
    assert client.get("/").status_code == 200
    again = client.get(reverse("otp_setup"))
    assert again.status_code == 302
    assert again.url == reverse("home")


@pytest.mark.django_db
def test_failed_code_keeps_the_same_backup_codes(member, client_for):
    user = member(Role.ORG_ADMIN)
    client = client_for(user)
    first = client.get(reverse("otp_setup")).context["backup_codes"]
    second = client.post(reverse("otp_setup"), {"token": "000000"}).context["backup_codes"]
    assert first == second


@pytest.mark.django_db
def test_login_with_device_needs_code(member, client_for):
    user = member(Role.KITCHEN_STAFF)
    device = confirmed_device(user)
    client = client_for(user)
    response = client.get("/receiving/")
    assert response.status_code == 302
    assert response.url.startswith(reverse("otp_verify"))
    assert client.get(reverse("otp_verify")).status_code == 200
    wrong = client.post(reverse("otp_verify"), {"token": "000000"})
    assert wrong.status_code == 200
    assert client.get("/receiving/").status_code == 302
    right = client.post(reverse("otp_verify") + "?next=/receiving/", {"token": code_of(device)})
    assert right.status_code == 302
    assert right.url == "/receiving/"
    assert client.get("/receiving/").status_code == 200


@pytest.mark.django_db
def test_verify_ignores_an_outside_next_address(member, client_for):
    user = member(Role.KITCHEN_STAFF)
    device = confirmed_device(user)
    response = client_for(user).post(
        reverse("otp_verify") + "?next=https://example.org/", {"token": code_of(device)}
    )
    assert response.url == reverse("home")


@pytest.mark.django_db
def test_setup_page_of_a_user_with_device_asks_for_the_code(member, client_for):
    user = member(Role.ORG_ADMIN)
    confirmed_device(user)
    response = client_for(user).get(reverse("otp_setup"))
    assert response.status_code == 302
    assert response.url == reverse("otp_verify")


@pytest.mark.django_db
def test_backup_code_works_one_time(member, client_for, client):
    user = member(Role.KITCHEN_STAFF)
    confirmed_device(user)
    backup = StaticDevice.objects.create(user=user, name="backup", confirmed=True)
    backup.token_set.create(token="abcd2345")
    first = client_for(user)
    assert first.post(reverse("otp_verify"), {"token": "abcd2345"}).status_code == 302
    assert first.get("/receiving/").status_code == 200
    from django.test import Client

    second = Client()
    second.force_login(user)
    response = second.post(reverse("otp_verify"), {"token": "abcd2345"})
    assert response.status_code == 200
    assert response.context["form"].errors["token"]
    assert second.get("/receiving/").status_code == 302


@pytest.mark.django_db
def test_other_roles_do_not_need_a_device(member, client_for):
    assert client_for(member(Role.KITCHEN_STAFF)).get("/").status_code == 200


@pytest.mark.django_db
def test_code_is_valid_for_a_short_time(member, client_for):
    user = member(Role.KITCHEN_STAFF)
    device = confirmed_device(user)
    with time_machine.travel(timezone.now(), tick=False) as traveller:
        code = code_of(device)
        traveller.shift(timedelta(minutes=5))
        response = client_for(user).post(reverse("otp_verify"), {"token": code})
    assert response.status_code == 200
