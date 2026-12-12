# Local setup

Run each command from the repo root.

## Install and start

1. Run `uv sync` to install the packages.
2. Run `uv run python manage.py migrate` to create the schema. A local start uses SQLite in `db.sqlite3`.
3. Run `uv run python manage.py seed_demo --seed 42` and then `uv run python manage.py seed_incident`.
4. Run `uv run python manage.py runserver`.
5. Open `http://127.0.0.1:8000/` in a browser.

The seed creates one user for each role.
The names and the roles are in the `README.md`, and the password is in `seed_demo.py`.
To use another database, set `DATABASE_URL`, for example `sqlite:////tmp/kt-live.sqlite3`.

## Daily commands

| Task | Command |
| --- | --- |
| All tests | `uv run pytest` |
| Lint | `uv run ruff check .` |
| Format | `uv run ruff format .` |
| Types | `uv run mypy kitchentrace` |
| Django system test | `uv run python manage.py check` |
| Migration drift | `uv run python manage.py makemigrations --check --dry-run` |
| Write the generated diagrams | `uv run python manage.py export_diagrams` |
| Read the documents as a site | `uv run --group docs mkdocs serve` |
| Render each diagram | `uv run python tools/render_mermaid.py` |

The tool `tools/render_mermaid.py` needs Node.js.

## Rules for a change

- Write the failing test first for each defect.
- End each commit subject with `[ai]`.
- Write user text in Vietnamese.
- Never catch `Exception` to hide a failure.

If you change a state table, the policy, or a model, run `uv run python manage.py export_diagrams` and commit the files that it writes.
The docs workflow runs the command with `--check` and fails for a stale file.
