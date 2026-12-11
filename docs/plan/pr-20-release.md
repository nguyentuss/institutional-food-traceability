# PR-20: release pipeline and operations documents

Goal: one tag produces a tested image, release notes, and published documents.

| Item | Value |
| --- | --- |
| Branch | `pr-20-release` |
| Depends on | PR-18, PR-19 |
| Defects closed | none |
| User review before merge | no. The user does three steps in the GitHub repo configuration |

## Read first

- `.github/workflows/ci.yml` and `docs.yml`.
- `Dockerfile`, `docker-compose.prod.yml`, and `.env.example`.
- `docs/security/threat-model.md` and `docs/architecture/deployment.md`.

## Files

| Path | Action | Notes |
| --- | --- | --- |
| `.github/workflows/release.yml` | create | See the job table |
| `.github/workflows/docs.yml` | edit | A publish job for a push to `main` |
| `.github/workflows/ci.yml` | edit | The lint job runs `actionlint` on each workflow file |
| `.github/CODEOWNERS` | create | The owner of the repo for each path |
| `.github/pull_request_template.md` | create | Why, What, Validation, and the three proof boxes |
| `CHANGELOG.md` | create | Keep a Changelog format, with the entry `0.2.0` |
| `pyproject.toml` | edit | `version = "0.2.0"` |
| `docs/ops/deploy.md` | create | See the outline below |
| `docs/ops/runbook.md` | create | See the outline below |
| `docs/dev/ci-cd.md` | create | One table of the workflows and one pipeline diagram |
| `mkdocs.yml` | edit | An `Operations` entry in the menu |
| `docker-compose.prod.yml` | edit | The `web` image comes from the variable `KT_IMAGE` |

No license file goes into the repo, because the user did not select a license.

## Release workflow

The workflow starts for a tag that matches `v*`.
It needs the permissions `contents: write` and `packages: write`.

| Job | Steps | Pass rule |
| --- | --- | --- |
| `verify` | Calls the CI workflow for the tag commit | Each CI job is green |
| `build` | Builds the image with the tag and the commit SHA as labels | The build ends with success |
| `smoke` | Starts the image with a PostgreSQL service, runs `migrate`, and reads `/healthz` and the login page | Both return 200, and `check --deploy` in the container prints no issue |
| `publish` | Pushes the image to `ghcr.io/<owner>/<repo>` with the version tag | The push ends with success |
| `release` | Creates the GitHub Release with generated notes | A tag with a hyphen, such as `v0.2.0-rc1`, becomes a pre-release |

- `publish` runs only after `smoke` passes, so no untested image reaches the registry.
- A tag without a hyphen also gets the image tag `latest`.
- The image tag never comes from user text. It comes from `github.ref_name` through an environment variable.

## Document publish

- The job builds the site with `mkdocs build --strict`, and publishes it with the GitHub Pages actions.
- It runs for a push to `main` that changes `docs/**`, `mkdocs.yml`, or `README.md`.
- It needs the permissions `pages: write` and `id-token: write`.

## Operations pages

`docs/ops/deploy.md`:

1. What the server needs: Docker with the compose plugin, a domain name, and a TLS proxy.
2. The environment file: each variable of section 12 of `contracts.md`, with its meaning and an example that is not a secret.
3. First start: pull the image, start `docker-compose.prod.yml`, and read `/healthz`.
4. The first organization and its admin: the command `create_org_admin` of PR-13.
5. A proxy example with one reverse proxy configuration, which sets `X-Forwarded-Proto`.

`docs/ops/runbook.md` has one section for each task.
Each section has the trigger, the numbered steps, and the result that shows success.

| Task | Content |
| --- | --- |
| Deploy a new version | Change `KT_IMAGE`, pull, run `migrate`, start `web`, read `/healthz` |
| Roll back | Set `KT_IMAGE` to the tag before. A migration that is not reversible needs a restore |
| Back up | `pg_dump` of the database, and an archive of the private file volume, both with a date |
| Restore | Restore both into a scratch stack, and run `verify_audit_chain` before the switch |
| Rotate the secret key | Move the old key to `SECRET_KEY_FALLBACKS`, set the new key, and remove the old key after one session limit |
| Audit chain | Run `verify_audit_chain` each day. A failure is a security event |
| Locked account | Wait 15 minutes, or reset the lock with the command of `django-axes` |
| Lost second factor | The organization admin resets the password, which removes the devices |

Add `SECRET_KEY_FALLBACKS` to the production module and to section 12 of `contracts.md`, as an optional list with commas.

## The part of the user

The agent cannot do these three steps.
Ask the user to do them before the live proof.

1. Turn on GitHub Pages with the source `GitHub Actions`.
2. Allow the workflow to write packages, and set the package visibility.
3. Protect `main`: one review, and the required jobs `lint`, `test`, `types`, `e2e`, `deploy-check`, `audit`, `secrets`, `image`, and `docs`.

## Steps

1. Write `release.yml`, and change `ci.yml` so that another workflow can call it.
2. Add the publish job to `docs.yml`.
3. Add `actionlint` to the lint job.
4. Write `CODEOWNERS`, the pull request template, and `CHANGELOG.md`.
5. Write the three document pages.
6. Set the version, and run `uv lock`.
7. Ask the user for the three configuration steps.
8. After the merge, ask the user before the push of the tag `v0.2.0-rc1`.
9. Run the proof commands.

The entry `0.2.0` in `CHANGELOG.md` has the groups Added, Changed, Fixed, Removed, and Security.
Take the items from the merged PRs, and name each defect id that a PR closed.

## Tests

| Test | File | Asserts |
| --- | --- | --- |
| `test_changelog_has_the_project_version` | `tests/unit/test_repo_hygiene.py` | `CHANGELOG.md` holds a title for the version of `pyproject.toml` |
| `test_env_example_lists_each_variable` | same | `.env.example` names each variable that the production module reads |
| `test_secret_key_fallbacks_are_read` | `tests/unit/test_settings.py` | Two keys with a comma give a list of two keys |

## Proof

- [ ] Unit: `uv run pytest` passes.
- [ ] Unit: `actionlint` prints no finding for the three workflow files.
- [ ] Unit: `uv run --group docs mkdocs build --strict` exits with 0.
- [ ] Live: after the user agrees, push the tag `v0.2.0-rc1`. Pass: each job of the release workflow is green.
- [ ] Live: run `docker run` with the image from the registry and test values. Pass: `/healthz` returns 200.
- [ ] Live: open the GitHub Pages URL. Pass: the home page and one architecture page load, with the diagrams as drawings.
- [ ] Live: follow the restore section of the runbook one time on a scratch stack. Pass: `verify_audit_chain` prints `ok`.
- [ ] Perf: skip, because no hot path changes.

## Do not

- Do not push a tag without the agreement of the user.
- Do not put a token or a password in a workflow file. Use `GITHUB_TOKEN` and the repo secrets.
- Do not add a license file.
- Do not publish the image from a pull request.
