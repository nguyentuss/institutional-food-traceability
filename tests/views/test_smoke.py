import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse

from kitchentrace.accounts.models import Membership
from kitchentrace.core.policy import POLICY
from kitchentrace.incidents.models import HoldAction, Incident
from kitchentrace.operations.models import Lot, ServingSession
from tests.views.routes import ROUTES

ROLES = [
    "KITCHEN_STAFF",
    "STOREKEEPER",
    "SITE_MANAGER",
    "FOOD_SERVICE_MANAGER",
    "INCIDENT_MANAGER",
    "AUTHORITY_READONLY",
    "ORG_ADMIN",
]

GET_ROUTES = [r for r in ROUTES if not r.post_only]


def _urls(org):
    session = ServingSession.objects.get(org=org, roster_ref="R-D1")
    incident = Incident.objects.get(org=org)
    objects = {
        "lot": Lot.objects.get(org=org, proxy_code="LOT-HP-0610-A"),
        "session": session,
        "meal": session.meals.order_by("pk").first(),
        "incident": incident,
        "hold": HoldAction.objects.filter(incident=incident).first(),
    }
    return [(r.name, r.url(objects), r.permission) for r in GET_ROUTES]


@pytest.mark.parametrize("role", ROLES)
def test_pages_render_for_role(seeded, role):
    user = get_user_model().objects.get(username=f"demo_{role.lower()}")
    assert Membership.objects.get(user=user).role == role
    client = Client()
    client.force_login(user)
    wrong = []
    for name, url, permission in _urls(seeded):
        expected = 200 if permission is None or POLICY.allows(role, permission) else 403
        status = client.get(url).status_code
        if status != expected:
            wrong.append((name, url, expected, status))
    assert wrong == []


def test_anonymous_user_goes_to_login(seeded):
    client = Client()
    wrong = []
    for name, url, _permission in _urls(seeded):
        if name == "home":
            continue  # the home page is public and shows a login link
        response = client.get(url)
        if response.status_code != 302 or not response["Location"].startswith("/accounts/login/"):
            wrong.append((name, response.status_code))
    assert wrong == []


def test_logout_needs_post(seeded):
    user = get_user_model().objects.get(username="demo_org_admin")
    client = Client()
    client.force_login(user)
    assert client.get(reverse("logout")).status_code == 405
    assert client.post(reverse("logout")).status_code == 302
    home = client.get(reverse("home"))
    assert "Đăng nhập" in home.content.decode()
    assert client.get(reverse("incident_list")).status_code == 302


def test_menu_has_logout_form(seeded):
    client = Client()
    client.force_login(get_user_model().objects.get(username="demo_org_admin"))
    html = client.get(reverse("home")).content.decode()
    assert 'method="post" action="/accounts/logout/"' in html
