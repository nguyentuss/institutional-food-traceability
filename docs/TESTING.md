# Testing
Run: `pytest -q`; seed: `python manage.py seed_demo --seed 42 && python manage.py seed_incident`; eval: `python manage.py evaluate`; metrics tests: `pytest -q -k evaluation`.
Layers: provenance unit (legal/illegal + fields); engine (forward/backward + gaps); transition guards (each gate blocks then passes); role crawl (AUTHORITY_READONLY POST → 403, no mutation); dossier reproducibility (bytes equal); banned-phrase grep over templates/ (must be empty); timed budgets (receiving <3min measured wall in test harness as <5s server-side; prep <1min as <3s).
Manual protocol: /receiving → /batches → /sessions → /incidents/<id>/trace → holds → report per demo script.
Paper baseline (manual): two-person team runs §14 scenario on paper+phone, timed; compare trace-back accuracy, false inclusion, report→scope, report→holds times vs system runs.
