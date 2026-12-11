# Conventions for each PR

These rules apply to each PR in this plan.
A spec can add a rule, but a spec cannot remove one.

## Tools and commands

The project uses Python 3.12 and `uv` after PR-01.
Run each command from the repo root.

| Task | Command |
| --- | --- |
| Install | `uv sync` |
| All tests | `uv run pytest` |
| One test | `uv run pytest tests/path/test_file.py::test_name` |
| Lint | `uv run ruff check .` |
| Format | `uv run ruff format .` |
| Django system test | `uv run python manage.py check` |
| Migration drift | `uv run python manage.py makemigrations --check --dry-run` |
| Create the schema | `uv run python manage.py migrate` |
| Seed data | `uv run python manage.py seed_demo --seed 42` and then `uv run python manage.py seed_incident` |
| Local server | `uv run python manage.py runserver` |

Before PR-01, no `uv.lock` exists.
For that one PR, create the environment with `uv venv` and `uv pip install -r requirements.txt Pillow`.

## Git rules

1. Run `git fetch origin`.
2. Create the branch from `origin/main` with the name in the spec, for example `pr-02-smoke-fixes`.
3. Keep one PR for one spec.
4. End each commit message with `[ai]`, for example `fix: remove stray endwith tags [ai]`.
5. Write commit messages in plain English, in the imperative mood.
6. Push the branch and open the PR after the user asks for it.
7. Ask the user before a force-push or a branch deletion.

Write each PR description in three sections.

| Section | Content |
| --- | --- |
| Why | The defect or the gap, with its id from `overview.md` |
| What | The change, as a short list |
| Validation | Each proof command of the spec, with the last lines of its output |

Do not mention AI help in a PR title or a PR description.
Do not add an `ai-assisted` label.

## Code rules

- Follow `contracts.md` for each name, path, and signature.
- A view handles HTTP only and calls a service.
- A service holds one use case, takes the organization as an argument, and writes the audit entry.
- A domain class imports nothing from `django.http` and nothing from a view module.
- Each query for tenant data starts from `for_org(org)`.
- Each POST passes through a Django form.
- Reuse a function, fixture, or helper before you write a new one.
- Catch an exception only for a known case, and then handle it or raise a clearer error.
- Never write `except Exception` to hide a failure.
- Keep comments short. Put causes, error output, and history in the PR description.
- Write user text in Vietnamese, as the present templates do.
- Never write these phrases in a template or a message: `contaminated`, `safe to eat`, `food poisoning confirmed`, `guilty`.

## Test rules

- Write the failing test first for each defect, and then write the fix.
- Assert what a user or a caller can observe, and not how the code works inside.
- Use `pytest.raises` for an expected error.
- Assert one exact status code.
- Build test data with the factories in `tests/factories.py` after PR-06.
- Use the `seeded` fixture only for trace ground truth and for smoke tests.
- Do not add a test that proves the same behavior as another test. Extend the other test.
- Keep each test independent of test order.

## Document rules

A lint hook reads each Markdown file on this machine.
Write documents, comments, and commit messages in plain English with these rules.

- Use at most 25 words in a sentence, and at most 20 words in an instruction.
- Put a condition at the start of a sentence: "If the build fails, read the log."
- Use `can`, `will`, and `must`. Do not use `should`, `would`, `may`, `might`, or `could`.
- Use simple tenses. Do not write `has been` or `have been`.
- Do not use contractions, semicolons, or long dashes.
- Write "make sure that" in place of `check`, `verify`, `confirm`, `validate`, and `ensure`.
- Write "configuration" in place of `config` and `settings`.
- Put each identifier, state name, command, and path in backticks.
- Do not use bold text or emoji.
- Write a fact one time, on the page that owns the topic, and link to that page.

## Proof of a PR

Each spec ends with three kinds of proof.

| Proof | Meaning |
| --- | --- |
| Unit | The named tests pass, and the full test suite passes |
| Live | A real run of the application shows the named result |
| Perf | A measured number stays inside the limit, or the spec says `skip` with a reason |

A PR is complete only after all three kinds pass.
Paste the command and the last lines of its output into the Validation section.
Never report a proof that you did not run.

## Live test setup

Use a scratch database for each live test.
After PR-05, set `DATABASE_URL=sqlite:////tmp/kt-live.sqlite3` before the commands.
Before PR-05, the database is `db.sqlite3` in the repo root, and git ignores that file.

1. Run `uv run python manage.py migrate`.
2. Run `uv run python manage.py seed_demo --seed 42`.
3. Run `uv run python manage.py seed_incident`.
4. Run `uv run python manage.py runserver`.
5. Open `http://127.0.0.1:8000/` in a browser.

The seed creates one user for each role.

| User name | Role |
| --- | --- |
| `demo_kitchen_staff` | `KITCHEN_STAFF` |
| `demo_storekeeper` | `STOREKEEPER` |
| `demo_site_manager` | `SITE_MANAGER` |
| `demo_food_service_manager` | `FOOD_SERVICE_MANAGER` |
| `demo_incident_manager` | `INCIDENT_MANAGER` |
| `demo_authority_readonly` | `AUTHORITY_READONLY` |
| `demo_org_admin` | `ORG_ADMIN` |

Read the demo password from `seed_demo.py`.
Do not print the password in a report or a PR.
The demo incident has the id 1 on a new database.

## Stop rules

Stop and ask the user in each of these cases.

- A step conflicts with the code in the repo.
- A dependency PR is not in `main`.
- A spec has the line `User review before merge: yes`, and the screens are ready for review.
- A proof fails two times after two different fixes.
- A step needs a secret, a paid service, or a change of the GitHub repo configuration.
- A third-party library does not offer the option that a spec names.

## Third-party libraries

A spec names a library and the behavior that the project needs.
Read the documents of the installed version before you write its configuration.
If an option name in a spec differs from the installed version, use the installed name and keep the behavior.

## Out of scope for all PRs

- A REST API.
- A single-page frontend or a JavaScript build step.
- An offline mode.
- Real SMS, Zalo, or email delivery of notifications.
- A user who belongs to two organizations.
