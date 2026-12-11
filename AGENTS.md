# Agent guide

KitchenTrace Respond is a Django 5.2 application with server-rendered templates.
The rules for each change are in `docs/plan/conventions.md`.
The shared names and signatures are in `docs/plan/contracts.md`.

## Commands

Run each command from the repo root.

- Install: `uv sync`
- All tests: `uv run pytest`
- One test: `uv run pytest tests/path/test_file.py::test_name`
- Types: `uv run mypy kitchentrace`
- Browser tests: `uv run pytest -m e2e`
- Coverage gate: `uv run python tools/coverage_gate.py --lines 90 --branches 80`
- Lint: `uv run ruff check .`
- Format: `uv run ruff format .`
- System test: `uv run python manage.py check`
- Migration drift: `uv run python manage.py makemigrations --check --dry-run`
- Schema: `uv run python manage.py migrate`
- Seed data: `uv run python manage.py seed_demo --seed 42` and then `uv run python manage.py seed_incident`
- Local server: `uv run python manage.py runserver`

## Rules

- Write the failing test first for each defect.
- End each commit subject with `[ai]`.
- Write user text in Vietnamese.
- Never catch `Exception` to hide a failure.
