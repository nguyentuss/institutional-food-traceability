from datetime import timedelta

import pytest
import time_machine
from django.urls import reverse
from django.utils import timezone

from kitchentrace.core.enums import Role
from tests.factories import MembershipFactory, UserFactory

PASSWORD = "TestPass123!"


@pytest.fixture
def lockout(settings):
    settings.AXES_ENABLED = True


@pytest.fixture
def staff(member):
    return member(Role.KITCHEN_STAFF)


def _login(client, user, password=PASSWORD):
    return client.post(reverse("login"), {"username": user.username, "password": password})


def test_anonymous_visitor_is_sent_to_the_login_page(client):
    response = client.get("/receiving/")
    assert response.status_code == 302
    assert response.url.startswith(reverse("login"))


def test_login_page_still_works(client):
    assert client.get(reverse("login")).status_code == 200


@pytest.mark.django_db
@pytest.mark.parametrize(
    "new_password",
    ["Short1!", "password1234", "48291736450192"],
    ids=["short", "common", "numeric"],
)
def test_weak_passwords_are_refused(new_password, staff, client_for):
    client = client_for(staff)
    response = client.post(
        reverse("password_change"),
        {"old_password": PASSWORD, "new_password1": new_password, "new_password2": new_password},
    )
    assert response.status_code == 200
    assert response.context["form"].errors["new_password2"]
    staff.refresh_from_db()
    assert staff.check_password(PASSWORD)


@pytest.mark.django_db
def test_strong_password_is_accepted(staff, client_for):
    client = client_for(staff)
    new = "Muoi-hai-ky-tu-dai-9"
    response = client.post(
        reverse("password_change"),
        {"old_password": PASSWORD, "new_password1": new, "new_password2": new},
    )
    assert response.status_code == 302
    staff.refresh_from_db()
    assert staff.check_password(new)
    assert client.get("/").status_code == 200


@pytest.mark.django_db
@pytest.mark.usefixtures("lockout")
def test_sixth_login_is_locked(client, staff):
    for _ in range(4):
        assert _login(client, staff, "wrong-password").status_code == 200
    _login(client, staff, "wrong-password")
    response = _login(client, staff)
    assert response.status_code == 429
    assert "accounts/locked.html" in [t.name for t in response.templates]
    assert "15 phút" in response.content.decode()


@pytest.mark.django_db
@pytest.mark.usefixtures("lockout")
def test_lock_ends_after_15_minutes(client, staff):
    with time_machine.travel(timezone.now(), tick=False) as traveller:
        for _ in range(5):
            _login(client, staff, "wrong-password")
        assert _login(client, staff).status_code == 429
        traveller.shift(timedelta(minutes=16))
        response = _login(client, staff)
    assert response.status_code == 302


@pytest.mark.django_db
@pytest.mark.usefixtures("lockout")
def test_success_resets_the_count(client, staff):
    for _ in range(4):
        _login(client, staff, "wrong-password")
    assert _login(client, staff).status_code == 302
    client.post(reverse("logout"))
    for _ in range(4):
        _login(client, staff, "wrong-password")
    assert _login(client, staff).status_code == 302


@pytest.mark.django_db
def test_inactive_user_cannot_log_in(client):
    user = UserFactory(is_active=False)
    MembershipFactory(user=user)
    response = _login(client, user)
    assert response.status_code == 200
    assert response.context["form"].non_field_errors()
    assert "_auth_user_id" not in client.session


@pytest.mark.django_db
def test_idle_session_ends(staff, client_for):
    with time_machine.travel(timezone.now(), tick=False) as traveller:
        client = client_for(staff)
        assert client.get("/").status_code == 200
        traveller.shift(timedelta(minutes=31))
        response = client.get("/receiving/")
    assert response.status_code == 302
    assert response.url.startswith(reverse("login"))


@pytest.mark.django_db
def test_active_session_stays_open_inside_the_idle_limit(staff, client_for):
    with time_machine.travel(timezone.now(), tick=False) as traveller:
        client = client_for(staff)
        traveller.shift(timedelta(minutes=29))
        assert client.get("/receiving/").status_code == 200


@pytest.mark.django_db
def test_session_ends_after_8_hours(staff, client_for):
    with time_machine.travel(timezone.now(), tick=False) as traveller:
        client = client_for(staff)
        for _ in range(23):
            traveller.shift(timedelta(minutes=20))
            assert client.get("/receiving/").status_code == 200
        traveller.shift(timedelta(minutes=20 * 2))
        response = client.get("/receiving/")
    assert response.status_code == 302
    assert response.url.startswith(reverse("login"))


@pytest.mark.django_db
def test_forced_password_change(member, client_for):
    user = member(Role.KITCHEN_STAFF)
    user.must_change_password = True
    user.save()
    client = client_for(user)
    for url in ("/", "/receiving/", "/trace/"):
        response = client.get(url)
        assert response.status_code == 302
        assert response.url == reverse("password_change")
    assert client.get(reverse("password_change")).status_code == 200
    new = "Muoi-hai-ky-tu-dai-9"
    client.post(
        reverse("password_change"),
        {"old_password": PASSWORD, "new_password1": new, "new_password2": new},
    )
    user.refresh_from_db()
    assert not user.must_change_password
    assert client.get("/").status_code == 200


@pytest.mark.django_db
def test_forced_change_lets_the_user_log_out(member, client_for):
    user = member(Role.KITCHEN_STAFF)
    user.must_change_password = True
    user.save()
    client = client_for(user)
    assert client.post(reverse("logout")).status_code == 302
    assert "_auth_user_id" not in client.session


@pytest.mark.django_db
def test_readonly_role_can_change_own_password(member, client_for):
    user = member(Role.AUTHORITY_READONLY)
    new = "Muoi-hai-ky-tu-dai-9"
    response = client_for(user).post(
        reverse("password_change"),
        {"old_password": PASSWORD, "new_password1": new, "new_password2": new},
    )
    assert response.status_code == 302
