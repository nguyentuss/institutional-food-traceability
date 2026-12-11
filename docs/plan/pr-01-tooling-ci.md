# PR-01: tooling and CI

Goal: a new clone installs with one command, and each later PR has a CI gate.

| Item | Value |
| --- | --- |
| Branch | `pr-01-tooling-ci` |
| Depends on | none |
| Defects closed | B9 |
| User review before merge | no |

## Read first

- `pyproject.toml`, `requirements.txt`, `Dockerfile`, and `README.md` in the repo.
- `conventions.md` in this folder.

## Files

| Path | Action | Notes |
| --- | --- | --- |
| `docs/plan/` | create | A copy of this plan folder, as the first commit |
| `AGENTS.md` | create | Commands and a link to `docs/plan/conventions.md`, at most 30 lines |
| `pyproject.toml` | rewrite | See the block below |
| `.python-version` | create | The one line `3.12` |
| `uv.lock` | create | The output of `uv lock` |
| `requirements.txt` | delete | `pyproject.toml` replaces it |
| `Dockerfile` | edit | Install from `uv.lock`. PR-15 rewrites the rest |
| `README.md` | edit | Replace the install lines with `uv sync`. PR-04 rewrites the rest |
| `.editorconfig` | create | UTF-8, LF, final newline, 4 spaces, 2 spaces for YAML and HTML |
| `.pre-commit-config.yaml` | create | Ruff lint, ruff format, and the basic file hooks |
| `.github/workflows/ci.yml` | create | See the block below |
| `.github/dependabot.yml` | create | Weekly updates for `uv` and `github-actions` |

## Target content

```toml
[project]
name = "kitchentrace"
version = "0.1.0"
description = "Food traceability and incident response for institutional kitchens"
requires-python = ">=3.12"
dependencies = [
    "django>=5.2,<5.3",
    "pillow>=10",
]

[dependency-groups]
dev = [
    "pytest>=8",
    "pytest-django>=4.8",
    "pytest-cov>=5",
    "ruff>=0.6",
    "pre-commit>=3.7",
]

[tool.uv]
package = false

[tool.pytest.ini_options]
DJANGO_SETTINGS_MODULE = "config.settings"
python_files = ["test_*.py"]
addopts = "--strict-markers --cov --cov-report=term-missing:skip-covered"

[tool.coverage.run]
source = ["accounts", "operations", "trace", "incidents", "evidence"]
omit = ["*/migrations/*"]

[tool.coverage.report]
fail_under = 80

[tool.ruff]
line-length = 100
target-version = "py312"
extend-exclude = ["*/migrations/*"]

[tool.ruff.lint]
select = ["E", "F", "W", "I", "UP", "B", "C4", "SIM", "DJ", "S", "BLE", "PT", "RUF"]
ignore = ["E501", "RUF001", "RUF002", "RUF003", "RUF012"]

[tool.ruff.lint.per-file-ignores]
"tests/*" = ["S101", "S105", "S106"]
```

```yaml
# .github/workflows/ci.yml
name: ci
on:
  pull_request:
  push:
    branches: [main]
concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: true
permissions:
  contents: read
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v5
        with:
          enable-cache: true
      - run: uv sync --frozen
      - run: uv run ruff check .
      - run: uv run ruff format --check .
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v5
        with:
          enable-cache: true
      - run: uv sync --frozen
      - run: uv run python manage.py check
      - run: uv run python manage.py makemigrations --check --dry-run
      - run: uv run pytest
```

```dockerfile
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY . .
ENV PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH"
RUN python manage.py collectstatic --noinput || true
CMD ["sh", "-c", "python manage.py migrate && python manage.py runserver 0.0.0.0:8000"]
```

## Steps

1. Copy the plan folder into the repo as `docs/plan/`, and commit it.
2. Write `pyproject.toml` and `.python-version` as shown.
3. Run `uv lock`, and then run `uv sync`.
4. Delete `requirements.txt`, and edit `Dockerfile` as shown.
5. In `README.md`, replace each `pip install` line with `uv sync`, and add `uv run` before each `python` command.
6. Run `uv run ruff check --fix .`, and then run `uv run ruff format .`.
7. Read the diff. Make sure that it holds import order and layout changes only.
8. Run `uv run ruff check . --statistics`, and read the findings that stay.
9. For each such finding, add one line to `per-file-ignores`, as the rule below says.
10. Write `.editorconfig`, `.pre-commit-config.yaml`, `.github/dependabot.yml`, and `.github/workflows/ci.yml`.
11. In the workflow, use the newest major version of each action.
12. Write `AGENTS.md`.
13. Run the proof commands.

Rule for step 9: this PR changes no behavior.
A finding that needs a behavior change stays, and a later PR removes it.
Write each line with a comment that names that PR.

```toml
"operations/views.py" = ["BLE001", "S112"]  # PR-08 removes this line
"incidents/views.py" = ["BLE001", "S112"]   # PR-08 removes this line
"trace/*.py" = ["BLE001"]                   # PR-09 removes this line
```

The baseline run found 8 `BLE001` findings and 2 `S112` findings.
Each one is a blind `except` block that a later PR deletes together with its cause.

Rule for the coverage gate: the measured baseline is 80% of lines.
If the first run shows a total below 80, set `fail_under` to that whole number.
Then write the number in the PR description.
PR-02 raises the gate to 80 again.

## Tests

This PR adds no test.
The 23 present tests are the safety net.

## Proof

- [ ] Unit: `uv run pytest` prints `23 passed`, and the coverage line shows no failure.
- [ ] Unit: `uv run ruff check .` and `uv run ruff format --check .` exit with 0.
- [ ] Unit: `uv run python manage.py makemigrations --check --dry-run` prints `No changes detected`.
- [ ] Live: clone the branch into a new folder, and run `uv sync` and then `uv run python manage.py check`. Pass: the output holds `System check identified no issues`.
- [ ] Live: in the same clone, run the live test setup from `conventions.md`, and open `/accounts/login/`. Pass: the login page shows.
- [ ] Live: after the push, the CI run of the PR is green in both jobs.
- [ ] Perf: `uv run pytest --durations=10`. The baseline is 18.5 s. Fail: more than 60 s.

## Do not

- Do not fix a blind `except` block in this PR.
- Do not change a view, a model, or a template.
- Do not run `pre-commit install`. The user decides that for each machine.
- Do not move Django to a new major version.
