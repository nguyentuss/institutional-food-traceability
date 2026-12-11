import pytest
from django.urls import get_resolver, resolve

from kitchentrace.core.enums import Role
from kitchentrace.core.policy import POLICY
from kitchentrace.core.views import PolicyRequiredMixin
from kitchentrace.operations.models import Delivery
from tests.views.routes import ROUTES

OUTSIDE_THE_TABLE = {"login", "logout", "set_language"}
READABLE = [r for r in ROUTES if not r.post_only]
REFUSED_POSTS = [
    (r, role)
    for r in ROUTES
    if r.needed_for_post and r.needed_for_post.is_write
    for role in Role
    if not POLICY.allows(role, r.needed_for_post)
]


def _id(value):
    return getattr(value, "name", str(value))


def test_route_table_matches_resolver():
    names = {key for key in get_resolver().reverse_dict if isinstance(key, str)}
    assert {r.name for r in ROUTES} == names - OUTSIDE_THE_TABLE


@pytest.mark.django_db
def test_each_view_uses_the_policy_mixin(route_objects):
    for route in ROUTES:
        view_class = resolve(route.url(route_objects)).func.view_class
        assert issubclass(view_class, PolicyRequiredMixin), route.name


@pytest.mark.django_db
@pytest.mark.parametrize("role", list(Role), ids=_id)
@pytest.mark.parametrize("route", READABLE, ids=_id)
def test_get(route, role, member, client_for, route_objects):
    allowed = route.permission is None or POLICY.allows(role, route.permission)
    response = client_for(member(role)).get(route.url(route_objects))
    assert response.status_code == (200 if allowed else 403)


@pytest.mark.django_db
@pytest.mark.parametrize(("route", "role"), REFUSED_POSTS, ids=lambda v: _id(v))
def test_post_refused(route, role, member, client_for, route_objects):
    response = client_for(member(role)).post(route.url(route_objects), {})
    assert response.status_code == 403


@pytest.mark.django_db
@pytest.mark.parametrize("route", [r for r in ROUTES if not r.self_service], ids=_id)
def test_readonly_role_cannot_post(route, member, client_for, route_objects, org):
    before = Delivery.objects.filter(org=org).count()
    response = client_for(member(Role.AUTHORITY_READONLY)).post(route.url(route_objects), {})
    assert response.status_code == 403
    assert Delivery.objects.filter(org=org).count() == before


@pytest.mark.django_db
def test_403_uses_the_page_template(member, client_for):
    response = client_for(member(Role.AUTHORITY_READONLY)).get("/receiving/")
    assert response.status_code == 403
    assert "403.html" in [t.name for t in response.templates]
    html = response.content.decode()
    assert 'aria-label="Điều hướng chính"' in html
    assert "receiving.view" in html
