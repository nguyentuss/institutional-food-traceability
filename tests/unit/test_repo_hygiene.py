import importlib.util
from pathlib import Path

from django.urls import reverse

ROOT = Path(__file__).resolve().parent.parent.parent


def _load_tool():
    spec = importlib.util.spec_from_file_location(
        "unescape_unicode", ROOT / "tools" / "unescape_unicode.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# The runtime values below hold one backslash, so the source needs two.
BS = "\\"


def test_unescape_joins_surrogate_pair():
    tool = _load_tool()
    assert tool.unescape_text(BS + "ud83d" + BS + "ude00") == "\U0001f600"


def test_unescape_keeps_control_and_quote_escapes():
    tool = _load_tool()
    for code in ("000a", "0022", "005c"):
        text = BS + "u" + code
        assert tool.unescape_text(text) == text
    assert tool.unescape_text(BS + "u00e1" + BS + "u000a") == "á" + BS + "u000a"


def test_unescape_keeps_escaped_backslash():
    tool = _load_tool()
    text = BS + BS + "u00e1"
    assert tool.unescape_text(text) == text


def test_repo_has_no_unicode_escape():
    tool = _load_tool()
    assert tool.find_escapes(ROOT) == []


def test_pages_load_no_remote_script(client):
    html = client.get(reverse("login")).content.decode()
    assert '<script src="http' not in html


def test_no_dead_module():
    assert importlib.util.find_spec("kitchentrace.incidents.permissions") is None


def _load_mermaid_tool():
    spec = importlib.util.spec_from_file_location(
        "render_mermaid", ROOT / "tools" / "render_mermaid.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_mermaid_blocks_finds_each_block(tmp_path):
    tool = _load_mermaid_tool()
    page = tmp_path / "page.md"
    page.write_text(
        "# Title\n\n```mermaid\nflowchart LR\n  A --> B\n```\n\ntext\n\n"
        "```mermaid\nsequenceDiagram\n  A->>B: hi\n```\n",
        encoding="utf-8",
    )
    blocks = tool.mermaid_blocks(page)
    assert blocks == [
        (3, "flowchart LR\n  A --> B"),
        (10, "sequenceDiagram\n  A->>B: hi"),
    ]


def test_mermaid_blocks_ignores_other_code(tmp_path):
    tool = _load_mermaid_tool()
    page = tmp_path / "page.md"
    page.write_text("```python\nprint(1)\n```\n", encoding="utf-8")
    assert tool.mermaid_blocks(page) == []


def test_changelog_has_the_project_version():
    import tomllib

    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"][
        "version"
    ]
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert f"## [{version}]" in changelog


def test_env_example_lists_each_variable():
    import re

    prod = (ROOT / "kitchentrace" / "settings" / "prod.py").read_text(encoding="utf-8")
    base = (ROOT / "kitchentrace" / "settings" / "base.py").read_text(encoding="utf-8")
    read = set(re.findall(r'(?:_required|_flag|environ\.get)\(\s*"([A-Z_]+)"', prod + base))
    read.discard("DJANGO_SETTINGS_MODULE")
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    named = set(re.findall(r"^#?\s*([A-Z][A-Z_]+)=", example, flags=re.M))
    assert read - named == set()
