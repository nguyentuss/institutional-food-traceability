# Deploy

This page tells an operator how to start KitchenTrace Respond on one server.
The stack is in `docker-compose.prod.yml`, and [Deployment](../architecture/deployment.md) explains its parts.
For day-two tasks, read the [runbook](runbook.md).

## What the server needs

- Docker with the compose plugin.
- A domain name that points to the server.
- A TLS proxy in front of port 8000. The stack has no proxy.
- Access to `ghcr.io`, to pull the image.

## The environment file

Copy `.env.example` to `.env` and set each value.
Never commit `.env`.
The production module stops at start if a required value is missing.

| Variable | Meaning | Example |
| --- | --- | --- |
| `DJANGO_SETTINGS_MODULE` | The configuration module. The image sets it | `kitchentrace.settings.prod` |
| `SECRET_KEY` | Random text of 50 characters or more | `a long random string` |
| `SECRET_KEY_FALLBACKS` | Optional old keys, with commas. Used to rotate the key | `old-key-one,old-key-two` |
| `ALLOWED_HOSTS` | Host names that the site serves, with commas | `kitchentrace.example.org` |
| `DATABASE_URL` | The database. The compose file sets it | `postgres://user:pass@db:5432/kitchentrace` |
| `LOG_LEVEL` | The level of the log | `INFO` |
| `KT_PRIVATE_MEDIA_ROOT` | The folder of the evidence files | `/var/lib/kitchentrace/media` |
| `KT_MAX_UPLOAD_BYTES` | The largest upload in bytes | `10485760` |
| `KT_SESSION_IDLE_SECONDS` | Idle time before a session ends | `1800` |
| `KT_OTP_REQUIRED_ROLES` | Roles that need a one-time code, with commas | `ORG_ADMIN` |
| `CSRF_TRUSTED_ORIGINS` | Origins with the scheme. Needed behind a proxy | `https://kitchentrace.example.org` |
| `SECURE_SSL_REDIRECT` | Set `0` only for a run without HTTPS | `1` |
| `SECURE_HSTS_SECONDS` | The HSTS time in seconds | `31536000` |

The compose file also reads these variables.

| Variable | Meaning | Example |
| --- | --- | --- |
| `POSTGRES_PASSWORD` | The database password. Required | `a database password` |
| `POSTGRES_USER` | The database user | `kitchentrace` |
| `POSTGRES_DB` | The database name | `kitchentrace` |
| `KT_IMAGE` | The image of the `web`, `migrate`, and `scheduler` services | `ghcr.io/owner/repo:0.2.0` |

## First start

1. Set `KT_IMAGE` in `.env` to the version tag of the image.
2. Run `docker compose -f docker-compose.prod.yml pull`.
3. Run `docker compose -f docker-compose.prod.yml up -d`.
4. Run `curl -H 'X-Forwarded-Proto: https' http://localhost:8000/healthz`.

The result is the status `200`.
If the status is not `200`, read the log with `docker compose -f docker-compose.prod.yml logs web`.

## The first organization and its admin

If the database is new, no user exists.
Create the first organization and its `ORG_ADMIN` with the command `create_org_admin`.

```bash
docker compose -f docker-compose.prod.yml run --rm web \
  python manage.py create_org_admin --org "Tên tổ chức" --username admin
```

The command prints a temporary password one time.
The admin must change it at the first login and must set up a one-time code.

## A proxy example

The proxy ends TLS and sends the request to port 8000.
It must set `X-Forwarded-Proto`, because the application reads that header to know that the request is HTTPS.
This example is for `nginx`.

```nginx
server {
    listen 443 ssl;
    server_name kitchentrace.example.org;

    ssl_certificate     /etc/letsencrypt/live/kitchentrace.example.org/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/kitchentrace.example.org/privkey.pem;

    client_max_body_size 12m;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

The proxy must set `X-Forwarded-For` to one address, because the lockout counts one proxy.
