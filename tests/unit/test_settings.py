import importlib
import importlib.util
import sys

import pytest
from django.core.exceptions import ImproperlyConfigured

PROD = "kitchentrace.settings.prod"
GOOD_KEY = "k" * 60


def _import_prod(monkeypatch, **env):
    for name in ("SECRET_KEY", "ALLOWED_HOSTS", "DATABASE_URL"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delitem(sys.modules, PROD, raising=False)
    return importlib.import_module(PROD)


def _full_env(**changes):
    env = {
        "SECRET_KEY": GOOD_KEY,
        "ALLOWED_HOSTS": "a.example.org, b.example.org",
        "DATABASE_URL": "sqlite:///:memory:",
    }
    env.update(changes)
    return {k: v for k, v in env.items() if v is not None}


@pytest.mark.parametrize("missing", ["SECRET_KEY", "ALLOWED_HOSTS", "DATABASE_URL"])
def test_prod_needs_each_variable(monkeypatch, missing):
    with pytest.raises(ImproperlyConfigured, match=missing):
        _import_prod(monkeypatch, **_full_env(**{missing: None}))


def test_prod_refuses_short_secret_key(monkeypatch):
    with pytest.raises(ImproperlyConfigured, match="SECRET_KEY"):
        _import_prod(monkeypatch, **_full_env(SECRET_KEY="k" * 20))


def test_prod_loads_with_all_values(monkeypatch):
    module = _import_prod(monkeypatch, **_full_env())
    assert module.DEBUG is False
    assert module.ALLOWED_HOSTS == ["a.example.org", "b.example.org"]


def test_base_has_debug_off_and_no_secret():
    from kitchentrace.settings import base

    assert base.DEBUG is False
    assert not hasattr(base, "SECRET_KEY")


def test_stdlib_trace_is_importable():
    import trace

    assert hasattr(trace, "Trace")


@pytest.mark.parametrize("name", ["accounts", "operations", "incidents", "evidence", "config"])
def test_no_top_level_app_package(name):
    assert importlib.util.find_spec(name) is None


def test_secret_key_fallbacks_are_read(monkeypatch):
    first, second = "o" * 60, "p" * 60
    module = _import_prod(monkeypatch, **_full_env(SECRET_KEY_FALLBACKS=f"{first}, {second}"))
    fallbacks = module.SECRET_KEY_FALLBACKS
    assert fallbacks == [first, second]


def test_secret_key_fallbacks_default_to_empty(monkeypatch):
    monkeypatch.delenv("SECRET_KEY_FALLBACKS", raising=False)
    module = _import_prod(monkeypatch, **_full_env())
    fallbacks = module.SECRET_KEY_FALLBACKS
    assert fallbacks == []
