# Threat model

This page lists what the application protects, who can attack it, and which control stops each threat.
The production values are in `kitchentrace/settings/prod.py`.

## Assets

- Trace records of lots, batches, and meal sessions.
- Incident records and the hold decisions.
- Evidence files in private storage.
- The audit log with its hash chain.
- Accounts, passwords, and one-time code devices.

## Actors

- The seven roles: `KITCHEN_STAFF`, `STOREKEEPER`, `SITE_MANAGER`, `FOOD_SERVICE_MANAGER`, `INCIDENT_MANAGER`, `AUTHORITY_READONLY`, and `ORG_ADMIN`.
- An outside attacker with no account.
- A user of another organization.

## Trust borders

```mermaid
flowchart LR
    browser[Browser] -->|HTTPS| proxy[TLS proxy]
    proxy -->|HTTP and X-Forwarded-Proto| app[Application]
    app -->|SQL| db[(Database)]
    app -->|File access| files[(Evidence volume)]
```

Each arrow crosses a border.
The proxy ends TLS and sets `X-Forwarded-Proto`.
The application trusts one proxy only.

## Threats and controls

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

## Open risks

- Uploads get no malware scan. A scan needs a separate service that the project does not run.
- Only the login has a rate limit. Other pages rely on the proxy for request limits.
- Files at rest have no encryption. The host disk or the volume must provide it.
- A database administrator can rewrite the full audit chain. The chain shows a partial change only.
- HSTS preload is off, and the check `security.W021` is silenced. A preload entry is hard to undo, so the owner of the domain must choose it.
