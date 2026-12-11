import pytest
from django.template.loader import render_to_string
from django.test import Client, override_settings
from django.urls import reverse


@pytest.mark.django_db
def test_error_pages_use_page_style(member, client_for):
    from kitchentrace.core.enums import Role

    client = client_for(member(Role.ORG_ADMIN))
    with override_settings(DEBUG=False):
        response = client.get("/khong-co-trang-nay/")
    assert response.status_code == 404
    assert "css/base.css" in response.content.decode()


def test_500_template_needs_no_context():
    html = render_to_string("500.html")
    assert "css/base.css" in html


@pytest.mark.django_db
def test_csrf_failure_uses_page_style(member):
    client = Client(enforce_csrf_checks=True)
    response = client.post(reverse("login"), {"username": "a", "password": "b"})
    assert response.status_code == 403
    assert "css/base.css" in response.content.decode()
