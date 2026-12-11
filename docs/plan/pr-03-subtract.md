# PR-03: remove dead parts

Goal: the repo holds no module, page, or script tag without a caller or a reader.

| Item | Value |
| --- | --- |
| Branch | `pr-03-subtract` |
| Depends on | PR-02 |
| Defects closed | B10 in part, B11, B12 |
| User review before merge | no |

## Read first

- `templates/base.html`, lines 1 to 10.
- `docs/IMPLEMENTATION_PLAN.md`, `docs/PRODUCT_SPEC.md`, and `PRODUCT.md`.
- The output of `grep -rl '\\u[0-9a-fA-F]\{4\}' --include='*.py' --include='*.md' --include='*.html' .`

## Present state

- 20 files hold literal `\uXXXX` escapes, so README shows the escape text of an arrow in the place of the arrow.
- `incidents/permissions.py` has no caller.
- `incidents/management/` and `trace/management/` hold empty packages.
- `templates/base.html` loads htmx from `unpkg.com`, and no template has an `hx-` attribute.
- `Dockerfile` hides a failure of `collectstatic` with `|| true`.
- `docs/IMPLEMENTATION_PLAN.md` points to a file that is not in the repo.

## Files

| Path | Action | Notes |
| --- | --- | --- |
| `tools/unescape_unicode.py` | create | See the contract below |
| the 20 files with escapes | edit | Only through the script |
| `incidents/permissions.py` | delete | No caller |
| `incidents/management/` | delete | Empty packages. PR-10 adds a real command |
| `trace/management/` | delete | Empty packages |
| `docs/IMPLEMENTATION_PLAN.md` | delete | Its target file does not exist |
| `docs/PRODUCT_SPEC.md` | delete | First move each fact that `PRODUCT.md` lacks into `PRODUCT.md` |
| `research-institutional-food-traceability.md` | move | To `docs/research/domain-research.md` |
| `research-notes.md` | move | To `docs/research/notes.md` |
| `templates/base.html` | edit | Remove the script tag for `unpkg.com` |
| `Dockerfile` | edit | Remove the `collectstatic` line |
| `.github/workflows/ci.yml` | edit | The lint job also runs `uv run python tools/unescape_unicode.py --check .` |
| `tests/test_repo_hygiene.py` | create | See the test table |

## Contract of the script

```python
# tools/unescape_unicode.py
ESCAPE = re.compile(r"(?<!\\)((?:\\u[0-9a-fA-F]{4})+)")
SUFFIXES = {".py", ".md", ".html", ".txt", ".toml", ".yml", ".yaml"}
SKIP_DIRS = {".git", ".venv", "node_modules", "migrations", "staticfiles"}


def find_escapes(root: Path) -> list[tuple[Path, int, str]]:
    """Each hit as (file, line number, matched text)."""


def unescape_text(text: str) -> str:
    """Replaces each run of escapes with its characters. Joins a surrogate pair into one character."""


def main(argv: list[str] | None = None) -> int:
    """`--check PATH` prints each hit and returns 1 for one or more hits.
    `--write PATH` rewrites the files and returns 0."""
```

The script keeps an escape for a control character, a quote, or a backslash, because the real character can break a string literal.
For each Python file, `--write` compares `ast.dump(ast.parse(old))` with `ast.dump(ast.parse(new))`.
If the two values differ, the script leaves the file unchanged and returns 1.
The script itself builds its pattern without a literal escape, so `--check` passes on the script.

## Steps

1. Write `tools/unescape_unicode.py` and `tests/test_repo_hygiene.py`. Make sure that the hygiene test fails.
2. Run `uv run python tools/unescape_unicode.py --write .`.
3. Read the diff of two Python files and two Markdown files by eye.
4. Delete the files and folders in the table.
5. Move the two research files with `git mv`.
6. Run `grep -rn -e IMPLEMENTATION_PLAN -e PRODUCT_SPEC -e research-notes -e research-institutional .`, and repair each link.
7. Remove the htmx script tag from `templates/base.html`.
8. Remove the `collectstatic` line from `Dockerfile`.
9. Add the `--check` step to the lint job.
10. Run the full test suite and the lint commands.

## Tests

| Test | Asserts |
| --- | --- |
| `test_unescape_joins_surrogate_pair` | `unescape_text` turns the two escapes of one emoji into one character |
| `test_unescape_keeps_control_and_quote_escapes` | The escapes for a newline, a quote, and a backslash stay as text |
| `test_unescape_keeps_escaped_backslash` | The text `\\u00e1` with two backslashes stays unchanged |
| `test_repo_has_no_unicode_escape` | `find_escapes(repo root)` returns an empty list |
| `test_pages_load_no_remote_script` | The login page holds no `<script src="http` text |
| `test_no_dead_module` | `importlib.util.find_spec("incidents.permissions")` returns `None` |

## Proof

- [ ] Unit: `uv run pytest` passes, and coverage is 80% or more.
- [ ] Unit: `uv run python tools/unescape_unicode.py --check .` exits with 0.
- [ ] Unit: `uv run python manage.py check` and the migration drift command pass.
- [ ] Live: run `uv run python manage.py seed_demo --seed 42` on a new database. Pass: the organization name in the database is `An Phát Catering`.
- [ ] Live: open `/accounts/login/` and `/` in the browser. Pass: the text shows Vietnamese characters, and the network panel shows no request to `unpkg.com`.
- [ ] Live: open `README.md` in a Markdown preview. Pass: no `\u` text shows.
- [ ] Perf: skip, because no hot path changes.

## Do not

- Do not edit a text file by hand to remove an escape. Use the script.
- Do not delete `trace/provenance.py`. PR-12 gives it a production caller.
- Do not delete `PRODUCT.md`, `DESIGN.md`, or the other pages in `docs/`. PR-04 and PR-19 replace them.
