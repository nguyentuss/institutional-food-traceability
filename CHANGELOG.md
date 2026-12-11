# Changelog

All notable changes to this project are in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.2.0] - 2026-12-11

### Added

- A `kitchentrace` package with one configuration module each for development, test, and production.
- A policy table that gives each role its permissions, with class-based views, forms, and services.
- A screen to create meals and to link batches to meals, which closes B13.
- A lineage graph that serves each trace, with gap nodes for each missing link.
- Incident and hold workflows with guards, held lots, and scheduled escalation of overdue holds.
- An audit hash chain, a private store for evidence files, and the command `verify_audit_chain`.
- Provenance changes and resolve actions for each exception queue.
- Password rules, lockout, session limits, one-time codes, and user management, with the command `create_org_admin`.
- English text, shared page parts, and capture forms that work on phones.
- An incident workspace with scope holds, a notification preview, and a keyboard trace explorer.
- The endpoint `/healthz`, a production image, and a production compose file.
- Browser tests, type analysis, a coverage gate, a deploy audit, a dependency audit, and a secret scan in CI.
- Product, architecture, security, developer, and operations pages, and a release workflow for the image.

### Changed

- The model uses constraints, relations, and enums in place of free text, as `contracts.md` says.
- A trace of user data reads the lineage graph in at most six queries.
- The duplicate delivery test compares local dates, which closes B5.
- A form reads number and date fields and shows an error for bad text, which closes B6.
- The sample form lists only the meals and batches of the organization, which closes B3.
- The project uses `uv` and Django 6.1.

### Fixed

- The incident workspace and the incident trace page no longer fail with `TemplateSyntaxError`, which closes B1.
- Logout sends a POST request, which closes B4.
- The run steps in the README work because the lock file holds Pillow, which closes B9.
- The report CSV and the trace no longer show data of another organization, which closes B2.
- A GET request from the read-only role no longer changes a hold, which closes B7.
- A confirmed hold blocks its lot, which closes B8.
- The README and the docs pages show real characters in place of escapes, which closes B11 and B12.
- Each provenance state has a production caller, which closes B10.

### Removed

- The model `IncidentTask` and the hold states that no code set.
- The module `incidents/permissions.py` and the old `trace` package.
- The literal unicode escapes in 20 files.

### Security

- Evidence files are private and are served only through views that check the organization.
- Uploads must pass an extension, a first-bytes, and a size test.
- Production stops without `SECRET_KEY`, `ALLOWED_HOSTS`, and `DATABASE_URL`, and it sets secure cookies, HSTS, and the proxy header.
- `SECRET_KEY_FALLBACKS` lets an operator rotate the secret key without ending sessions.
- The image runs as a user without root rights.
