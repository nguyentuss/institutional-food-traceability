import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from kitchentrace.core.enums import Role
from kitchentrace.evidence.models import AuditEntry


@pytest.fixture
def admin_client(member, client_for):
    return client_for(member(Role.ORG_ADMIN))


@pytest.mark.django_db
def test_admin_sees_own_org_users_only(admin_client, member, other_org):
    own = member(Role.KITCHEN_STAFF)
    stranger = member(Role.KITCHEN_STAFF, org=other_org)
    response = admin_client.get(reverse("user_list"))
    html = response.content.decode()
    assert own.username in html
    assert stranger.username not in html
    assert admin_client.get(reverse("user_edit", args=[stranger.pk])).status_code == 404
    assert admin_client.post(reverse("user_reset_password", args=[stranger.pk])).status_code == 404


@pytest.mark.django_db
def test_temporary_password_shows_one_time(admin_client):
    response = admin_client.post(
        reverse("user_new"),
        {"username": "storekeeper_1", "role": Role.STOREKEEPER, "full_name": "An", "email": ""},
    )
    assert response.status_code == 200
    assert response["Cache-Control"] == "no-store"
    password = response.context["password"]
    assert password in response.content.decode()
    user = get_user_model().objects.get(username="storekeeper_1")
    assert user.must_change_password
    for name, args in (("user_list", []), ("user_edit", [user.pk]), ("user_new", [])):
        page = admin_client.get(reverse(name, args=args))
        assert password not in page.content.decode()


@pytest.mark.django_db
def test_create_with_a_used_name_shows_an_error(admin_client, member):
    taken = member(Role.KITCHEN_STAFF)
    response = admin_client.post(
        reverse("user_new"), {"username": taken.username, "role": Role.STOREKEEPER}
    )
    assert response.status_code == 200
    assert response.context["form"].errors["username"]


@pytest.mark.django_db
def test_edit_changes_the_role(admin_client, member):
    user = member(Role.KITCHEN_STAFF)
    page = admin_client.get(reverse("user_edit", args=[user.pk]))
    assert page.context["form"].initial["role"] == Role.KITCHEN_STAFF
    response = admin_client.post(
        reverse("user_edit", args=[user.pk]),
        {"role": Role.SITE_MANAGER, "is_active": "on", "full_name": "", "email": ""},
    )
    assert response.status_code == 302
    user.refresh_from_db()
    assert user.membership.role == Role.SITE_MANAGER


@pytest.mark.django_db
def test_edit_of_the_last_admin_shows_the_rule(member, client_for):
    admin = member(Role.ORG_ADMIN)
    response = client_for(admin).post(
        reverse("user_edit", args=[admin.pk]),
        {"role": Role.KITCHEN_STAFF, "is_active": "on", "full_name": "", "email": ""},
    )
    assert response.status_code == 200
    assert response.context["form"].non_field_errors()


@pytest.mark.django_db
def test_reset_shows_a_new_password_one_time(admin_client, member, org):
    user = member(Role.KITCHEN_STAFF)
    response = admin_client.post(reverse("user_reset_password", args=[user.pk]))
    assert response.status_code == 200
    password = response.context["password"]
    user.refresh_from_db()
    assert user.check_password(password)
    assert user.must_change_password
    assert AuditEntry.objects.for_org(org).filter(action="user.reset_password").count() == 1
    assert admin_client.get(reverse("user_list")).content.decode().count(password) == 0
    assert admin_client.get(reverse("user_reset_password", args=[user.pk])).status_code == 405


@pytest.mark.django_db
def test_menu_shows_user_link_to_admin_only(member, client_for):
    admin_html = client_for(member(Role.ORG_ADMIN)).get("/").content.decode()
    staff_html = client_for(member(Role.KITCHEN_STAFF)).get("/").content.decode()
    assert reverse("user_list") in admin_html
    assert reverse("user_list") not in staff_html
    assert reverse("password_change") in staff_html
