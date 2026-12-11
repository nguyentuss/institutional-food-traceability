import pytest
from django.test import override_settings
from django.urls import reverse

from kitchentrace.core.enums import Role


def _get(client, name):
    return client.get(reverse(name))


@pytest.mark.django_db
@pytest.mark.parametrize("name", ["login", "home"])
def test_response_has_csp(name, member, client_for):
    client = client_for(member(Role.ORG_ADMIN))
    response = _get(client, name)
    policy = response["Content-Security-Policy"]
    assert "script-src 'self'" in policy
    assert "unsafe-inline" not in policy
    assert "unsafe-eval" not in policy
    for part in ("default-src 'self'", "object-src 'none'", "frame-ancestors 'none'"):
        assert part in policy


@pytest.mark.django_db
def test_response_has_frame_nosniff_referrer(client):
    response = client.get(reverse("login"))
    assert response["X-Frame-Options"] == "DENY"
    assert response["X-Content-Type-Options"] == "nosniff"
    assert response["Referrer-Policy"] == "same-origin"


@pytest.mark.django_db
def test_hsts_header_with_https(client):
    with override_settings(
        SECURE_HSTS_SECONDS=31536000,
        SECURE_HSTS_INCLUDE_SUBDOMAINS=True,
        SECURE_SSL_REDIRECT=False,
    ):
        response = client.get(reverse("login"), secure=True)
    assert response["Strict-Transport-Security"] == "max-age=31536000; includeSubDomains"
