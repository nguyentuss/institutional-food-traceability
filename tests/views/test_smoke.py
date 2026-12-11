import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse

from kitchentrace.accounts.models import Membership
from kitchentrace.accounts.permissions import can
from kitchentrace.incidents.models import Incident
from kitchentrace.operations.models import Lot, ServingSession

ROLES = [
    "KITCHEN_STAFF",
    "STOREKEEPER",
    "SITE_MANAGER",
    "FOOD_SERVICE_MANAGER",
    "INCIDENT_MANAGER",
    "AUTHORITY_READONLY",
    "ORG_ADMIN",
]

PAGES = [
    ("home", {}, None),
    ("receiving", {}, "receiving.create"),
    ("receiving_new", {}, "receiving.create"),
    ("batches", {}, "batch.create"),
    ("batch_new", {}, "batch.create"),
    ("sessions", {}, "session.create"),
    ("session_new", {}, "session.create"),
    ("samples", {}, "sample.create"),
    ("sample_new", {}, "sample.create"),
    ("exceptions", {}, "exceptions.view"),
    ("trace_explorer", {}, "trace.view"),
    ("trace_forward", {"lot_id": "LOT"}, "trace.view"),
    ("trace_backward_session", {"session_id": "SESSION"}, "trace.view"),
    ("trace_backward_meal", {"meal_id": "MEAL"}, "trace.view"),
    ("incident_list", {}, "trace.view"),
    ("incident_new", {}, "incident.create"),
    ("incident_detail", {"pk": "INCIDENT"}, "trace.view"),
    ("incident_transition", {"pk": "INCIDENT"}, "incident.transition"),
    ("incident_trace", {"pk": "INCIDENT"}, "trace.view"),
    ("incident_holds", {"pk": "INCIDENT"}, "trace.view"),
    ("hold_new", {"pk": "INCIDENT"}, "hold.manage"),
    ("incident_notify", {"pk": "INCIDENT"}, "notify.send"),
    ("evidence_list", {}, "evidence.view"),
    ("evidence_new", {}, "evidence.create"),
    ("incident_report", {"pk": "INCIDENT"}, "report.view"),
    ("audit_list", {}, "report.view"),
]


def _urls(org):
    lot = Lot.objects.get(org=org, proxy_code="LOT-HP-0610-A")
    session = ServingSession.objects.get(org=org, roster_ref="R-D1")
    meal = session.meals.order_by("pk").first()
    ids = {
        "LOT": lot.pk,
        "SESSION": session.pk,
        "MEAL": meal.pk,
        "INCIDENT": Incident.objects.get(org=org).pk,
    }
    rows = []
    for name, kwargs, action in PAGES:
        real = {k: ids[v] for k, v in kwargs.items()}
        rows.append((name, reverse(name, kwargs=real), action))
    return rows


@pytest.mark.parametrize("role", ROLES)
def test_pages_render_for_role(seeded, role):
    user = get_user_model().objects.get(username=f"demo_{role.lower()}")
    assert Membership.objects.get(user=user).role == role
    client = Client()
    client.force_login(user)
    wrong = []
    for name, url, action in _urls(seeded):
        expected = 200 if action is None or can(role, action) else 403
        status = client.get(url).status_code
        if status != expected:
            wrong.append((name, url, expected, status))
    assert wrong == []


def test_anonymous_user_goes_to_login(seeded):
    client = Client()
    wrong = []
    for name, url, _action in _urls(seeded):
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
