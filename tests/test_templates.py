from pathlib import Path

import pytest
from django.conf import settings
from django.template.loader import get_template

TEMPLATE_DIR = Path(settings.BASE_DIR) / "templates"
NAMES = sorted(str(p.relative_to(TEMPLATE_DIR)) for p in TEMPLATE_DIR.rglob("*.html"))


@pytest.mark.parametrize("name", NAMES)
def test_template_compiles(name):
    get_template(name)
