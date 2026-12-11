import pytest
from django.conf import settings
from django.urls import reverse

from kitchentrace.core.enums import Role
from tests.views.routes import ROUTES

GET_ROUTES = [r for r in ROUTES if not r.post_only and not r.fragment]


@pytest.mark.django_db
@pytest.mark.parametrize("route", GET_ROUTES, ids=lambda r: r.name)
def test_page_renders_in_english(route, member, client_for, route_objects):
    client = client_for(member(Role.ORG_ADMIN))
    client.cookies[settings.LANGUAGE_COOKIE_NAME] = "en"
    response = client.get(route.url(route_objects))
    if "text/html" not in response["Content-Type"]:
        pytest.skip("not an HTML page")
    html = response.content.decode()
    assert '<html lang="en"' in html
    assert ">Deliveries<" in html


@pytest.mark.django_db
def test_language_switch_keeps_page(member, client_for):
    client = client_for(member(Role.ORG_ADMIN))
    response = client.post(reverse("set_language"), {"language": "en", "next": "/receiving/"})
    assert response.status_code == 302
    assert response["Location"] == "/receiving/"
    assert '<html lang="en"' in client.get("/receiving/").content.decode()


@pytest.mark.django_db
def test_footer_offers_both_languages(member, client_for):
    html = client_for(member(Role.ORG_ADMIN)).get("/").content.decode()
    assert 'name="language" value="vi"' in html
    assert 'name="language" value="en"' in html
