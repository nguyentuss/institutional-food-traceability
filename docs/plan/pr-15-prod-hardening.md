# PR-15: production configuration and image

Goal: the image is safe to put on a server, and CI stops an unsafe configuration or a vulnerable dependency.

| Item | Value |
| --- | --- |
| Branch | `pr-15-prod-hardening` |
| Depends on | PR-14 |
| Defects closed | the Docker risk and the five deploy warnings of `overview.md` |
| User review before merge | no |

## Read first

- Section 12 of `contracts.md`.
- `kitchentrace/settings/base.py` and `prod.py`, `Dockerfile`, and `docker-compose.yml`.
- The documents of the installed versions of `django-csp`, `whitenoise`, and `django-axes`.

## Present state

- The image runs the Django development server as root.
- `manage.py check --deploy` printed five warnings at the baseline: W004, W008, W009, W012, and W016.
- No response carries a Content Security Policy.
- No health URL exists.

## Files

| Path | Action | Notes |
| --- | --- | --- |
| `kitchentrace/settings/base.py` | edit | Content Security Policy, frame rule, referrer rule, WhiteNoise middleware |
| `kitchentrace/settings/prod.py` | edit | See the configuration table |
| `kitchentrace/core/middleware.py` | create | `HealthCheckMiddleware` |
| `templates/base.html` | edit | One `meta` tag with the htmx configuration |
| `Dockerfile` | rewrite | See the block below |
| `.dockerignore` | create | `.git`, `.venv`, `db.sqlite3*`, `private_media`, `tests`, `docs`, `node_modules` |
| `docker-compose.yml` | edit | Development: the dev configuration, SQLite, and the scheduler |
| `docker-compose.prod.yml` | create | `db`, `migrate`, `web`, and `scheduler` |
| `.env.example` | edit | Each variable of section 12, with a comment and no real value |
| `.github/workflows/ci.yml` | edit | Four new jobs. See the job table |
| `docs/security/threat-model.md` | create | See the outline below |
| `mkdocs.yml` | edit | A `Security` entry in the menu |
| `pyproject.toml` | edit | Runtime dependencies `gunicorn`, `whitenoise`, and `django-csp` |

## Configuration

| Topic | Target behavior |
| --- | --- |
| Content Security Policy | `default-src 'self'`, `script-src 'self'`, `style-src 'self'`, `img-src 'self'`, `object-src 'none'`, `base-uri 'self'`, `form-action 'self'`, `frame-ancestors 'none'` |
| htmx | The `meta` tag turns off the indicator style block and `eval`, so the policy needs no exception |
| Frames | `X_FRAME_OPTIONS = "DENY"` |
| Referrer | `SECURE_REFERRER_POLICY = "same-origin"` |
| HTTPS | `SECURE_SSL_REDIRECT` from the environment, default on. `SECURE_PROXY_SSL_HEADER` for `X-Forwarded-Proto` |
| HSTS | `SECURE_HSTS_SECONDS` from the environment, default one year, with subdomains |
| HSTS preload | Off. Add `security.W021` to `SILENCED_SYSTEM_CHECKS`, and give the reason in the threat model |
| Cookies | The session cookie and the CSRF cookie are `Secure` and `HttpOnly`, with `SameSite=Lax` |
| CSRF origins | `CSRF_TRUSTED_ORIGINS` from the environment, as a list with commas |
| Static files | WhiteNoise with compressed files and hashed names in production |
| Lockout address | `django-axes` reads the client address behind one proxy |

`HealthCheckMiddleware` is the first middleware.
For `GET /healthz`, it runs `SELECT 1`, and returns 200 with the text `ok`, or 503 for a database error.
It answers before the host test and before the HTTPS redirect, so a container probe needs no host name.

```dockerfile
FROM python:3.12-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.5 /uv /usr/local/bin/uv
RUN apt-get update && apt-get install -y --no-install-recommends gettext && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY . .
RUN SECRET_KEY=build-only-build-only-build-only-build-only-build-only ALLOWED_HOSTS=localhost \
    DATABASE_URL=sqlite:////tmp/build.sqlite3 DJANGO_SETTINGS_MODULE=kitchentrace.settings.prod \
    .venv/bin/python manage.py collectstatic --noinput

FROM python:3.12-slim
RUN useradd --system --uid 10001 --create-home app
WORKDIR /app
COPY --from=build --chown=app:app /app /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 DJANGO_SETTINGS_MODULE=kitchentrace.settings.prod
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"]
CMD ["gunicorn", "kitchentrace.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--access-logfile", "-"]
```

Use a fixed tag for each base image, and the newest stable `uv` tag.

`docker-compose.prod.yml`:

| Service | Image | Notes |
| --- | --- | --- |
| `db` | `postgres:16` | A named volume, and a health command with `pg_isready` |
| `migrate` | the application image | Runs `python manage.py migrate`, and starts after `db` is healthy |
| `web` | the application image | Starts after `migrate` ends with success. Port 8000. A named volume at `KT_PRIVATE_MEDIA_ROOT` |
| `scheduler` | the application image | The escalation loop of PR-10 |

## CI jobs

| Job | Command | Pass rule |
| --- | --- | --- |
| `deploy-check` | `uv run python manage.py check --deploy --fail-level WARNING` with the production module and dummy values | Exit 0 |
| `audit` | `uv export --frozen --no-dev -o req.txt` and then `uvx pip-audit -r req.txt --strict` | No known vulnerability |
| `secrets` | `gitleaks detect --redact` in its container image, on the full history | No finding |
| `image` | `docker build`, then a container with a PostgreSQL service | `/healthz` returns 200, `id -u` is not 0, and the size is under 300 MB |

## Threat model page

1. Assets: trace records, incident records, evidence files, the audit log, and accounts.
2. Actors: the seven roles, an outside attacker, and a user of another organization.
3. One Mermaid `flowchart` with the trust borders: browser, proxy, application, database, and file volume.
4. One table with a row for each threat: the threat, the control, and the test that proves the control.
5. Open risks, each with its reason.

| Threat | Control | Test |
| --- | --- | --- |
| Read across organizations | `for_org` and `assert_same_org` | `tests/views/test_tenant_sweep.py` |
| Action without permission | `Policy` and `PolicyRequiredMixin` | `tests/views/test_policy_matrix.py` |
| Script injection | Template escaping and the Content Security Policy | `tests/views/test_no_inline_code.py`, `tests/unit/test_prod_security.py` |
| Request forgery | CSRF tokens and `SameSite` cookies | `test_csrf_failure_uses_page_style` |
| Harmful upload | Type list, first bytes, size limit, private storage | `tests/unit/test_upload_rules.py` |
| Change of the audit log | Hash chain and write rules | `tests/services/test_audit_log.py` |
| Password guess | Lockout, password rules, second factor | `tests/views/test_auth.py`, `tests/views/test_otp.py` |
| Stolen session | Secure cookies, idle limit, session limit | `tests/views/test_auth.py` |
| Secret in the repo | `gitleaks` job | CI |
| Vulnerable dependency | `pip-audit` job and Dependabot | CI |
| Unsafe default | The production module stops without its variables | `tests/unit/test_settings.py` |

List these open risks on the page.

- Uploads get no malware scan.
- Only the login has a rate limit.
- Files at rest have no encryption.
- A database administrator can rewrite the full audit chain.

## Steps

1. Write `tests/unit/test_prod_security.py` and the health tests. Make sure that they fail.
2. Add the three packages, and run `uv lock`.
3. Add the policy, the header values, and WhiteNoise to the base configuration.
4. Add the cookie, HTTPS, and HSTS values to the production module.
5. Write `HealthCheckMiddleware`.
6. Open each main page with the browser console open, and remove each policy violation.
7. Rewrite `Dockerfile`, and write `.dockerignore` and the two compose files.
8. Add the four CI jobs.
9. Write the threat model page.
10. Run the proof commands.

## Tests

| Test | File | Asserts |
| --- | --- | --- |
| `test_prod_cookie_and_https_values` | `tests/unit/test_prod_security.py` | The production module has the cookie, redirect, and HSTS values of the table |
| `test_response_has_csp[route]` | `tests/views/test_security_headers.py` | The header holds `script-src 'self'` and no `unsafe-inline` |
| `test_response_has_frame_nosniff_referrer` | same | `X-Frame-Options: DENY`, `nosniff`, and `same-origin` |
| `test_hsts_header_with_https` | same | With the production values, a secure request gets the HSTS header |
| `test_healthz_is_200_for_any_host` | `tests/views/test_health.py` | `GET /healthz` with the host `10.0.0.5` returns 200 and `ok` |
| `test_healthz_is_503_without_database` | same | With a cursor that raises `OperationalError`, the status is 503 |
| `test_healthz_needs_no_login_and_no_redirect` | same | The response is not a redirect with `SECURE_SSL_REDIRECT` on |
| `test_htmx_meta_configuration` | `tests/views/test_no_inline_code.py` | The base page holds the `meta` tag with both values off |

## Proof

- [ ] Unit: `uv run pytest` passes, and coverage is 85% or more.
- [ ] Unit: the `deploy-check` command prints `System check identified no issues`. The baseline is five warnings.
- [ ] Live: write a local `.env` with test values and `SECURE_SSL_REDIRECT=0`, and run `docker compose -f docker-compose.prod.yml up --build`. Pass: each service starts.
- [ ] Live: run the two seed commands in the `web` container, and walk the demo flow at `http://localhost:8000/`. Pass: the browser console shows no policy violation.
- [ ] Live: run `curl -s -o /dev/null -w '%{http_code}' http://localhost:8000/healthz`. Pass: `200`.
- [ ] Live: run `docker compose -f docker-compose.prod.yml exec web id -u`. Pass: the number is `10001`.
- [ ] Perf: `docker image ls` for the new image. Record the size of the `main` image first. Fail: more than 300 MB.

## Do not

- Do not add `unsafe-inline` or `unsafe-eval` to the policy.
- Do not put a real secret in `.env.example` or in a compose file.
- Do not run `migrate` in the start command of `web`.
- Do not add a TLS proxy to the compose file. PR-20 documents the proxy.
