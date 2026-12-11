# Testing

Run all tests with `uv run pytest`.
The configuration turns each warning into an error and holds a coverage gate in CI.
A test asserts what a user or a caller can observe, and not how the code works inside.

## Layout

| Folder | Holds | Example |
| --- | --- | --- |
| `tests/unit/` | Enums, policy, rules, graph assembly, workflows, upload rules, audit hash. No browser and mostly no database. | `tests/unit/test_policy.py` |
| `tests/services/` | One file for each service class. Each test starts from a factory. | `tests/services/test_hold_service.py` |
| `tests/views/` | The policy matrix, the tenant sweep, smoke tests, templates, and form errors. | `tests/views/test_policy_matrix.py` |
| `tests/e2e/` | Browser tests with the marker `e2e`. They need Chromium and a live server. | `tests/e2e/test_full_flow.py` |
| `tests/golden/` | The recorded trace results that the trace tests compare with. | `tests/golden/traces.json` |

## Data and fixtures

- `tests/factories.py` holds one factory for each model. A factory for a child object takes the organization from its parent.
- The fixture `member` returns `make(role, org=org)`, and `client_for` returns a client that is logged in as a user.
- Use the `seeded` fixture only for trace ground truth and for smoke tests.
- `tests/views/routes.py` has one row for each URL name. A change that adds a URL adds its row.

## Browser tests

Run `uv run pytest -m e2e`.
If Chromium is already on the machine, set `KT_E2E_CHROMIUM` to its path.
The browser tests also run the accessibility tool `axe` and fail for a serious or critical finding.

## Proof of the generated files

`tests/unit/test_export_diagrams.py` makes sure that the diagrams and the permission table match the code.
If it fails, run `uv run python manage.py export_diagrams`.

## Manual protocol

1. Open `/receiving/`, `/batches/`, and `/sessions/` and read the records of the demo day.
2. Open the demo incident and read its trace, its holds, and its notifications.
3. Open its report and read the dossier.

The command `uv run python manage.py evaluate` compares the trace with the ground truth of the seed.
