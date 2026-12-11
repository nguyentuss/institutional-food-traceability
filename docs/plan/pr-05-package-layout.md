# PR-05: one package and a configuration for each environment

Goal: all code lives in the package `kitchentrace`, and an unsafe production start is not possible.

| Item | Value |
| --- | --- |
| Branch | `pr-05-package-layout` |
| Depends on | PR-03 |
| Defects closed | the default configuration risk, and the `trace` name risk |
| User review before merge | no |

## Read first

- `config/settings.py`, `config/urls.py`, `manage.py`, `config/wsgi.py`, and `config/asgi.py`.
- Sections 1 and 12 of `contracts.md`.

## Files

| From | To |
| --- | --- |
| `accounts/` | `kitchentrace/accounts/` |
| `operations/` | `kitchentrace/operations/` |
| `incidents/` | `kitchentrace/incidents/` |
| `evidence/` | `kitchentrace/evidence/` |
| `trace/` | `kitchentrace/lineage/` |
| `trace/templatetags/` | `kitchentrace/core/templatetags/` |
| `config/literals.py` | `kitchentrace/core/literals.py`, until PR-06 deletes it |
| `config/settings.py` | `kitchentrace/settings/base.py` |
| `config/urls.py` | `kitchentrace/urls.py` |
| `config/wsgi.py`, `config/asgi.py` | `kitchentrace/wsgi.py`, `kitchentrace/asgi.py` |

| Path | Action | Notes |
| --- | --- | --- |
| `kitchentrace/__init__.py` | create | Empty |
| `kitchentrace/core/__init__.py`, `kitchentrace/core/apps.py` | create | `CoreConfig`, with the SQLite WAL receiver in `ready()` |
| each `apps.py` of the five apps | create | Name and label from section 1 of `contracts.md` |
| `kitchentrace/settings/dev.py`, `prod.py`, `test.py` | create | See the blocks below |
| `manage.py` | edit | Default module `kitchentrace.settings.dev` |
| `pyproject.toml` | edit | Module names, coverage source, ruff paths, and two new dependencies |
| `.env.example`, `docker-compose.yml` | edit | The variable names of section 12 of `contracts.md` |
| `.github/workflows/ci.yml` | edit | The test job runs on SQLite and on PostgreSQL |
| `tests/test_settings.py` | create | See the test table |
| `config/` | delete | After the moves |

Add the runtime dependencies `dj-database-url` and `psycopg[binary]`.

## Target content

```python
# kitchentrace/settings/base.py  (only the lines that change)
BASE_DIR = Path(__file__).resolve().parent.parent.parent
DEBUG = False
ALLOWED_HOSTS: list[str] = []
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "kitchentrace.core",
    "kitchentrace.accounts",
    "kitchentrace.operations",
    "kitchentrace.lineage",
    "kitchentrace.incidents",
    "kitchentrace.evidence",
]
ROOT_URLCONF = "kitchentrace.urls"
WSGI_APPLICATION = "kitchentrace.wsgi.application"
DATABASES = {
    "default": dj_database_url.config(
        env="DATABASE_URL", default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}", conn_max_age=600
    )
}
LOGGING["root"]["level"] = os.environ.get("LOG_LEVEL", "INFO")
# No SECRET_KEY in this module.
```

```python
# kitchentrace/settings/dev.py
from .base import *  # noqa: F403

DEBUG = True
SECRET_KEY = "dev-only-key-not-for-production"  # noqa: S105
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]", ".localhost"]
```

```python
# kitchentrace/settings/test.py
from .base import *  # noqa: F403

SECRET_KEY = "test-only-key"  # noqa: S105
ALLOWED_HOSTS = ["testserver", "localhost"]
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
```

```python
# kitchentrace/settings/prod.py
from .base import *  # noqa: F403


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"Set the environment variable {name}.")
    return value


DEBUG = False
SECRET_KEY = _required("SECRET_KEY")
if len(SECRET_KEY) < 50:
    raise ImproperlyConfigured("SECRET_KEY must have 50 characters or more.")
ALLOWED_HOSTS = [h.strip() for h in _required("ALLOWED_HOSTS").split(",") if h.strip()]
DATABASES = {"default": dj_database_url.parse(_required("DATABASE_URL"), conn_max_age=600)}
```

The codemod below rewrites the import lines.
Run it one time from the repo root after the `git mv` commands, and do not commit it.

```python
import pathlib, re

RULES = [
    (r"^(\s*)(from|import) trace\b", r"\1\2 kitchentrace.lineage"),
    (r"^(\s*)(from|import) config\.literals\b", r"\1\2 kitchentrace.core.literals"),
    (r"^(\s*)(from|import) config\b", r"\1\2 kitchentrace"),
    (r"^(\s*)(from|import) (accounts|operations|incidents|evidence)\b", r"\1\2 kitchentrace.\3"),
]
for path in pathlib.Path(".").rglob("*.py"):
    if ".venv" in path.parts:
        continue
    text = path.read_text(encoding="utf-8")
    new = text
    for pattern, repl in RULES:
        new = re.sub(pattern, repl, new, flags=re.M)
    if new != text:
        path.write_text(new, encoding="utf-8")
```

## Steps

1. Create `kitchentrace/` and move each folder with `git mv`, so that git keeps the history.
2. Run the codemod.
3. Move the template tags to `kitchentrace/core/templatetags/`.
4. Write one `apps.py` for each app, and use the full names in `INSTALLED_APPS`.
5. Run `grep -rnE "[\"'](accounts|operations|incidents|evidence|trace|config)\." --include='*.py' --include='*.toml' --include='*.yml' .`.
6. Repair each module path in a string: middleware, `include()`, `handler403`, `handler404`, and patch targets in tests.
7. Split the configuration into the four modules as shown.
8. Move the WAL receiver from the configuration module into `CoreConfig.ready()`.
9. Set the default module in `manage.py`, `wsgi.py`, `asgi.py`, and `pyproject.toml`, as section 12 of `contracts.md` says.
10. Give the CI test job a matrix with `sqlite` and `postgres`, and a `postgres:16` service for the second entry.
11. Run the proof commands.

In step 10, the PostgreSQL entry sets `DATABASE_URL=postgres://postgres:postgres@localhost:5432/kitchentrace`.
The service needs a health command, so that the tests start after the database is ready.

## Tests

| Test | Asserts |
| --- | --- |
| `test_prod_needs_secret_key` | The import of the production module raises `ImproperlyConfigured` with the text `SECRET_KEY` |
| `test_prod_needs_allowed_hosts` | The same error with the text `ALLOWED_HOSTS` |
| `test_prod_needs_database_url` | The same error with the text `DATABASE_URL` |
| `test_prod_refuses_short_secret_key` | A key of 20 characters raises `ImproperlyConfigured` |
| `test_prod_loads_with_all_values` | With the three variables, `DEBUG` is `False`, and `ALLOWED_HOSTS` holds the two given hosts |
| `test_base_has_debug_off_and_no_secret` | `base.DEBUG` is `False`, and the module has no `SECRET_KEY` attribute |
| `test_stdlib_trace_is_importable` | `import trace` gives a module with the attribute `Trace` |
| `test_no_top_level_app_package` | `find_spec` returns `None` for `accounts`, `operations`, `incidents`, `evidence`, and `config` |

Each production test sets the environment with `monkeypatch`, removes the module from `sys.modules`, and imports it with `importlib`.

## Proof

- [ ] Unit: `uv run pytest` passes on SQLite.
- [ ] Unit: with a local PostgreSQL in `DATABASE_URL`, `uv run pytest` passes. If no local PostgreSQL exists, the CI matrix is the proof.
- [ ] Unit: `uv run python manage.py makemigrations --check --dry-run` prints `No changes detected`.
- [ ] Live: run `DJANGO_SETTINGS_MODULE=kitchentrace.settings.prod uv run python manage.py check`. Pass: the command stops with `Set the environment variable SECRET_KEY.`
- [ ] Live: do the live test setup, log in as `demo_kitchen_staff`, and open `/receiving/`, `/batches/`, and `/sessions/`. Pass: the three pages render.
- [ ] Perf: `uv run pytest --durations=10`. Fail: more than 60 s. Expect a lower time, because the test configuration uses a fast password hasher.

## Do not

- Do not change a model, a view, or a URL path.
- Do not rename an app label, except `trace` to `lineage`. The migrations depend on the labels.
- Do not put a real secret in a file.
