# KitchenTrace Respond — MVP
Trace-and-respond for one institutional catering operation (Vietnam).
Problem: which lots went into served meals, who ate them. Product: capture delivery\u2192batch\u2192meal\u2192session links, then suspect-lot trace + holds + gated notifications + dossier, uncertainty explicit.
Contents: Django 5 + SQLite WAL + templates/HTMX; apps accounts/operations/trace/incidents/evidence.
Run: `cp .env.example .env` then `uv sync && uv run python manage.py migrate && uv run python manage.py runserver` or `docker compose up`.
Seed/demo: `uv run python manage.py seed_demo --seed 42 && uv run python manage.py seed_incident` then open `/receiving \u2192 /batches \u2192 /sessions \u2192 /incidents/<id>/trace \u2192 holds \u2192 report`.
Tests: `uv run pytest -q`; metrics: `uv run pytest -q -k evaluation`; eval table: `uv run python manage.py evaluate`.
Limitations: single deployment/SQLite; SIMULATED external notify (demo only); lab docs attached never interpreted; no ERP/POS/AI/OCR/sensors/blockchain.
Non-goals: multi-org exchange, national platform, diagnostics/guilt verdicts.
