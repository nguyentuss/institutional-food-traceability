"""Fixtures for the browser tests. Run them with `uv run pytest -m e2e`."""

import base64
import os

import pytest
from axe_playwright_python.sync_playwright import Axe
from django.conf import settings
from django.test import Client

SERIOUS = {"serious", "critical"}

# The sync Playwright API runs an event loop, and the Django ORM refuses to run inside it.
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")


def pytest_collection_modifyitems(items):
    for item in items:
        if "tests/e2e" in str(item.path).replace("\\", "/"):
            item.add_marker(pytest.mark.e2e)


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args):
    """Use a browser that is already on the machine when `KT_E2E_CHROMIUM` names it."""
    args = dict(browser_type_launch_args)
    executable = os.environ.get("KT_E2E_CHROMIUM")
    if executable:
        args["executable_path"] = executable
        args["args"] = ["--no-sandbox"]
    return args


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    return {**browser_context_args, "locale": "vi-VN"}


@pytest.fixture
def login_as(live_server):
    """Returns `login(page, user)`. The session cookie of the user goes into the browser."""

    def login(page, user):
        client = Client()
        client.force_login(user)
        page.context.add_cookies(
            [
                {
                    "name": settings.SESSION_COOKIE_NAME,
                    "value": client.cookies[settings.SESSION_COOKIE_NAME].value,
                    "url": live_server.url,
                }
            ]
        )

    return login


@pytest.fixture
def axe_scan():
    """Returns `scan(page)`. The result holds the serious and critical violations of the page."""

    def scan(page):
        results = Axe().run(page)
        return [v for v in results.response["violations"] if v.get("impact") in SERIOUS]

    return scan


# A PNG of one pixel. The upload rules read the type from the content of the file.
PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/"
    "iZk9HQAAAABJRU5ErkJggg=="
)


@pytest.fixture
def png_file(tmp_path):
    """The path of a small PNG file for an upload field."""
    path = tmp_path / "bang-chung.png"
    path.write_bytes(PNG_BYTES)
    return path
