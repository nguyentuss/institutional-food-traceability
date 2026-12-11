from unittest import mock

import pytest
from django.db import OperationalError
from django.test import override_settings


@pytest.mark.django_db
def test_healthz_is_200_for_any_host(client):
    response = client.get("/healthz", HTTP_HOST="10.0.0.5")
    assert response.status_code == 200
    assert response.content == b"ok"


def test_healthz_is_503_without_database(client):
    with mock.patch("kitchentrace.core.middleware.connection") as connection:
        connection.cursor.side_effect = OperationalError("down")
        response = client.get("/healthz")
    assert response.status_code == 503


@pytest.mark.django_db
@override_settings(SECURE_SSL_REDIRECT=True)
def test_healthz_needs_no_login_and_no_redirect(client):
    response = client.get("/healthz")
    assert response.status_code == 200
