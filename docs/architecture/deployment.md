# Deployment

The production stack is in `docker-compose.prod.yml`.
The image is built from `Dockerfile` and runs as a user without root rights.
A TLS proxy in front of the stack is outside the file.

## Containers and volumes

```mermaid
flowchart LR
    proxy[TLS proxy] -->|HTTP, port 8000| web[web: gunicorn]
    migrate[migrate: runs once] --> db[(db: PostgreSQL 16)]
    web --> db
    scheduler[scheduler: escalate_overdue_holds every 5 minutes] --> db
    web --> media[(volume media)]
    db --- dbdata[(volume db-data)]
```

- `migrate` runs `manage.py migrate` and exits. The `web` and `scheduler` containers wait for it to finish.
- `web` serves the pages and the static files, and it reads and writes the evidence files in the volume `media`.
- `scheduler` loops over the command that escalates overdue holds. No message broker is in the stack.
- The database is PostgreSQL in production and SQLite for a local start, as [ADR 0004](../adr/0004-postgresql-production-sqlite-local.md) says.
- Evidence files are private and are served only through views, as [ADR 0007](../adr/0007-private-evidence-storage.md) says.

## Environment variables

The production module `kitchentrace.settings.prod` reads each secret from the environment and stops if one is missing.

| Variable | Default | Needed in production |
| --- | --- | --- |
| `DJANGO_SETTINGS_MODULE` | `kitchentrace.settings.dev` for `manage.py`, `kitchentrace.settings.prod` for the image | yes |
| `SECRET_KEY` | none | yes, 50 characters or more |
| `ALLOWED_HOSTS` | none | yes, a list with commas |
| `DATABASE_URL` | `sqlite:///<repo>/db.sqlite3` in development | yes |
| `KT_PRIVATE_MEDIA_ROOT` | `<repo>/private_media` | yes |
| `KT_MAX_UPLOAD_BYTES` | `10485760` | no |
| `KT_SESSION_IDLE_SECONDS` | `1800` | no |
| `KT_OTP_REQUIRED_ROLES` | `ORG_ADMIN` | no, a list with commas |
| `CSRF_TRUSTED_ORIGINS` | empty | yes, behind a proxy |
| `SECURE_SSL_REDIRECT` | on in production | no |
| `SECURE_HSTS_SECONDS` | `31536000` in production | no |
| `LOG_LEVEL` | `INFO` | no |

The compose file also reads `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB`.
`POSTGRES_PASSWORD` is required.
