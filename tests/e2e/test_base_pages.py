import pytest

from kitchentrace.core.enums import Role

pytestmark = pytest.mark.e2e


def test_login_page_passes_axe(live_server, page, axe_scan):
    page.goto(f"{live_server.url}/accounts/login/")
    assert axe_scan(page) == []


def test_home_page_has_no_sideways_scroll_at_360(live_server, page, member, login_as):
    login_as(page, member(Role.ORG_ADMIN))
    page.set_viewport_size({"width": 360, "height": 800})
    page.goto(f"{live_server.url}/")
    widths = page.evaluate(
        "[document.documentElement.scrollWidth, document.documentElement.clientWidth,"
        " window.innerWidth]"
    )
    assert widths[0] == widths[2]
