# Testing
Run: `pytest -q`; seed: `python manage.py seed_demo --seed 42 && python manage.py seed_incident`; eval: `python manage.py evaluate`; metrics tests: `pytest -q -k evaluation`.
Layers: provenance unit (legal/illegal + fields); engine (forward/backward + gaps); transition guards (each gate blocks then passes); role crawl (AUTHORITY_READONLY POST \u2192 403, no mutation); dossier reproducibility (bytes equal); banned-phrase grep over templates/ (must be empty); timed budgets (receiving <3min measured wall in test harness as <5s server-side; prep <1min as <3s).
Manual protocol: /receiving \u2192 /batches \u2192 /sessions \u2192 /incidents/<id>/trace \u2192 holds \u2192 report per demo script.
Paper baseline (manual): two-person team runs \u00a714 scenario on paper+phone, timed; compare trace-back accuracy, false inclusion, report\u2192scope, report\u2192holds times vs system runs.
