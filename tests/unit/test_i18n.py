import re
from pathlib import Path

import polib
import pytest
from django.conf import settings

TEMPLATE_DIR = Path(settings.BASE_DIR) / "templates"
TEMPLATES = sorted(TEMPLATE_DIR.rglob("*.html"))
VIETNAMESE = re.compile(
    "[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]", re.IGNORECASE
)
BLOCK_BODY = re.compile(
    r"(\{%\s*blocktranslate[^%]*%\}).*?\{%\s*endblocktranslate\s*%\}", re.DOTALL
)
TRANSLATED = [
    re.compile(r"\{%\s*translate\s[^%]*%\}"),
    re.compile(r"\{#.*?#\}", re.DOTALL),
    re.compile(r"_\((?:\"[^\"]*\"|'[^']*')\)"),
]


def _uncovered_lines(text):
    text = BLOCK_BODY.sub(r"\1", text)
    for pattern in TRANSLATED:
        text = pattern.sub("", text)
    return [line.strip() for line in text.splitlines() if VIETNAMESE.search(line)]


@pytest.mark.parametrize("path", TEMPLATES, ids=lambda p: str(p.relative_to(TEMPLATE_DIR)))
def test_templates_have_no_plain_text(path):
    assert _uncovered_lines(path.read_text(encoding="utf-8")) == []


def test_english_catalog_is_complete():
    catalog = polib.pofile(str(Path(settings.BASE_DIR) / "locale/en/LC_MESSAGES/django.po"))
    assert [
        e.msgid for e in catalog if not e.obsolete and not e.msgstr and not e.msgstr_plural
    ] == []
    assert [e.msgid for e in catalog if "fuzzy" in e.flags] == []
