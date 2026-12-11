import json
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest
from django.conf import settings
from django.contrib.staticfiles import finders

from kitchentrace.core.enums import Role
from tests.views.routes import ROUTES

TEMPLATE_DIR = Path(settings.BASE_DIR) / "templates"
GET_ROUTES = [r for r in ROUTES if not r.post_only]
STATIC_TAG = re.compile(r"""\{%\s*static\s+['"]([^'"]+)['"]\s*%\}""")


class InlineCodeFinder(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found: list[str] = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "style":
            self.found.append("style element")
        if (
            tag == "script"
            and not attributes.get("src")
            and (attributes.get("type") != "application/json")
        ):
            self.found.append("script element without src")
        self.found.extend(f"{name} attribute" for name in attributes if name == "style")
        self.found.extend(f"{name} attribute" for name in attributes if name.startswith("on"))


@pytest.mark.django_db
@pytest.mark.parametrize("route", GET_ROUTES, ids=lambda r: r.name)
def test_page_has_no_inline_code(route, member, client_for, route_objects):
    response = client_for(member(Role.ORG_ADMIN)).get(route.url(route_objects))
    if "text/html" not in response["Content-Type"]:
        pytest.skip("not an HTML page")
    finder = InlineCodeFinder()
    finder.feed(response.content.decode())
    assert finder.found == []


def test_each_static_path_exists():
    paths = {
        path
        for template in TEMPLATE_DIR.rglob("*.html")
        for path in STATIC_TAG.findall(template.read_text(encoding="utf-8"))
    }
    assert paths
    assert [p for p in sorted(paths) if not finders.find(p)] == []


@pytest.mark.django_db
def test_htmx_meta_configuration(client):
    html = client.get("/accounts/login/").content.decode()
    match = re.search(r"""<meta name="htmx-config" content='([^']+)'""", html)
    assert match
    assert json.loads(match.group(1)) == {"includeIndicatorStyles": False, "allowEval": False}
