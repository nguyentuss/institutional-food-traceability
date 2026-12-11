# PR-18: full browser test and stricter CI gates

Goal: CI proves the full flow in a real browser on each PR, and stops untyped or untested code.

| Item | Value |
| --- | --- |
| Branch | `pr-18-e2e-gates` |
| Depends on | PR-15, PR-16, PR-17 |
| Defects closed | none |
| User review before merge | no |

## Read first

- `tests/e2e/conftest.py` and the two browser test files of PR-16 and PR-17.
- `.github/workflows/ci.yml` and the test part of `pyproject.toml`.
- The test rules in `conventions.md`.

## Files

| Path | Action | Notes |
| --- | --- | --- |
| `tests/e2e/test_full_flow.py` | create | One test for the full flow |
| `tests/e2e/conftest.py` | edit | Helpers `login_as`, `axe_scan`, and one upload file |
| `tools/coverage_gate.py` | create | Reads `coverage.json`, and applies one limit for lines and one for branches |
| `pyproject.toml` | edit | mypy configuration, branch coverage, strict pytest options, new dev dependencies |
| `.github/workflows/ci.yml` | edit | Jobs `types` and `e2e`. The test job uses the coverage gate |
| the older test files | edit | See the cleanup rules |
| each `kitchentrace/**/*.py` | edit | Type hints only, as far as mypy needs them |

Add the dev dependencies `mypy` and `django-stubs`.

## Full flow test

The test uses the live server fixture, an empty database, one organization, and one user for each role from the factories.
Each step uses the screen, as a user does.

| Step | Role | Action | Assertion |
| --- | --- | --- | --- |
| 1 | `STOREKEEPER` | Record a delivery with two rows, one without a lot code | The list shows the delivery |
| 2 | `KITCHEN_STAFF` | Record a batch with both lots and a new meal | The list shows the batch |
| 3 | `SITE_MANAGER` | Record a session with the meal, a roster reference, and a headcount | The list shows the session |
| 4 | `KITCHEN_STAFF` | Record a sample for the meal | The sample has its batch and its session |
| 5 | `SITE_MANAGER` | Report an incident with the first lot and the session | The workspace shows `REPORTED` |
| 6 | `INCIDENT_MANAGER` | Open the trace of the incident | The trace shows the session and the group |
| 7 | `INCIDENT_MANAGER` | Move to `UNDER_INVESTIGATION`, and create the scope holds | Two holds show, and the lot is `HELD` |
| 8 | `STOREKEEPER` | Close one hold with a PNG file | The hold shows its closed state and a file link |
| 9 | `INCIDENT_MANAGER` | Move to `CONTAINED`, and notify the authority | The log shows the send with the simulated mark |
| 10 | `INCIDENT_MANAGER` | Add a lab document, the cause, and the corrective actions. Move to `RESOLVED` | The workspace shows `RESOLVED` |
| 11 | `FOOD_SERVICE_MANAGER` | Move to `DOCUMENTED`, and open the report | The report shows a digest of 64 hex characters |
| 12 | `AUTHORITY_READONLY` | Open the report and the audit page | Both pages render, and the report page has no form |

- After each step, `axe_scan(page)` asserts that the page has no serious or critical violation.
- The test runs at 1280 px. Steps 1 to 4 run a second time at 360 px in a second test.
- The test ends with `call_command("verify_audit_chain")`, which must print `ok`.

## Gates

| Gate | Configuration | Pass rule |
| --- | --- | --- |
| Types | `mypy kitchentrace` with the `django-stubs` plugin, `disallow_untyped_defs`, and `warn_unused_ignores` | Exit 0 |
| Line coverage | `branch = true`, then `tools/coverage_gate.py --lines 90 --branches 80` | Both limits pass |
| Pytest | `--strict-markers`, `--strict-config`, `xfail_strict = true`, and `filterwarnings = ["error"]` with named exceptions | No warning becomes a failure without a named reason |
| Browser | `uv run pytest -m e2e` in the job `e2e`, with Chromium | Each browser test passes |
| Time | The sum of all jobs of one CI run | Under 10 minutes |

The mypy configuration leaves out `migrations` and `tests`.
A `type: ignore` comment needs an error code and a reason of one line.

## Cleanup rules for the older tests

- Replace each `try` and `except` in a test with `pytest.raises`.
- Replace each status assertion with a set, such as `in (200, 302)`, with one exact status.
- Delete a test that proves the same behavior as a generated policy test or a tenant test.
- Replace hand-built rows with factories, unless the test needs the seed data.
- Give each test a name that says the behavior.

List each deleted test in the PR description, with the test that covers its behavior.

## Steps

1. Write `test_full_flow.py`, and run it. Repair each defect that it finds in its own commit.
2. Add mypy, run it, and add type hints until it passes.
3. Turn on branch coverage, write the gate script, and add tests until both limits pass.
4. Turn on the strict pytest options, and repair each warning.
5. Apply the cleanup rules.
6. Add the two CI jobs, with a cache for the browser download.
7. Run the proof commands.

If step 1 finds a defect that needs a design change, stop and ask the user.

## Tests

| Test | File | Asserts |
| --- | --- | --- |
| `test_full_flow_desktop` | `tests/e2e/test_full_flow.py` | The twelve steps of the table |
| `test_capture_flow_phone` | same | Steps 1 to 4 at 360 px |
| `test_gate_fails_under_line_limit` | `tests/unit/test_coverage_gate.py` | A report with 89% of lines returns exit code 1 |
| `test_gate_fails_under_branch_limit` | same | A report with 79% of branches returns exit code 1 |
| `test_gate_passes_at_limits` | same | 90% and 80% return exit code 0 |

## Proof

- [ ] Unit: `uv run pytest` passes, and `uv run python tools/coverage_gate.py --lines 90 --branches 80` exits with 0.
- [ ] Unit: `uv run mypy kitchentrace` prints `Success`.
- [ ] Unit: `uv run pytest -m e2e` passes.
- [ ] Live: the browser test is the live proof. Run `uv run pytest -m e2e tests/e2e/test_full_flow.py --headed` one time, and watch the twelve steps.
- [ ] Live: after the push, each CI job is green.
- [ ] Perf: the metric is the total time of one CI run. Fail: more than 10 minutes.

## Do not

- Do not lower a limit to make a gate pass.
- Do not add a `# pragma: no cover` comment without a reason of one line.
- Do not mark a failing test as expected to fail.
- Do not call a service from the browser test. Each step uses the screen.
