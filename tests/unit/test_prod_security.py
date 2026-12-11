import importlib
import sys

import pytest

PROD = "kitchentrace.settings.prod"


@pytest.fixture
def prod(monkeypatch):
    env = {
        "SECRET_KEY": "k" * 60,
        "ALLOWED_HOSTS": "a.example.org",
        "DATABASE_URL": "sqlite:///:memory:",
        "CSRF_TRUSTED_ORIGINS": "https://a.example.org, https://b.example.org",
    }
    for name in ("SECURE_SSL_REDIRECT", "SECURE_HSTS_SECONDS"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delitem(sys.modules, PROD, raising=False)
    return importlib.import_module(PROD)


def test_prod_cookie_and_https_values(prod):
    assert prod.SESSION_COOKIE_SECURE is True
    assert prod.SESSION_COOKIE_HTTPONLY is True
    assert prod.SESSION_COOKIE_SAMESITE == "Lax"
    assert prod.CSRF_COOKIE_SECURE is True
    assert prod.CSRF_COOKIE_HTTPONLY is True
    assert prod.CSRF_COOKIE_SAMESITE == "Lax"
    assert prod.SECURE_SSL_REDIRECT is True
    assert prod.SECURE_PROXY_SSL_HEADER == ("HTTP_X_FORWARDED_PROTO", "https")
    assert prod.SECURE_HSTS_SECONDS == 31536000
    assert prod.SECURE_HSTS_INCLUDE_SUBDOMAINS is True
    assert prod.SECURE_HSTS_PRELOAD is False
    assert "security.W021" in prod.SILENCED_SYSTEM_CHECKS
    assert prod.CSRF_TRUSTED_ORIGINS == ["https://a.example.org", "https://b.example.org"]
    assert prod.AXES_IPWARE_PROXY_COUNT == 1
    assert "whitenoise" in prod.STORAGES["staticfiles"]["BACKEND"]


def test_prod_redirect_and_hsts_follow_environment(monkeypatch, prod):
    monkeypatch.setenv("SECURE_SSL_REDIRECT", "0")
    monkeypatch.setenv("SECURE_HSTS_SECONDS", "60")
    monkeypatch.delitem(sys.modules, PROD, raising=False)
    module = importlib.import_module(PROD)
    assert module.SECURE_SSL_REDIRECT is False
    assert module.SECURE_HSTS_SECONDS == 60
