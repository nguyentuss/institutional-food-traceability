# CI and release

Three workflows in `.github/workflows/` run the tests, publish the documents, and release the image.
For the steps that an operator follows after a release, read [Deploy](../ops/deploy.md) and the [runbook](../ops/runbook.md).

## Workflows

| Workflow | File | Starts for | Result |
| --- | --- | --- | --- |
| `ci` | `ci.yml` | a pull request, a push to `main`, and a call from `release` | The jobs `lint`, `test`, `types`, `e2e`, `deploy-check`, `audit`, `secrets`, and `image` |
| `docs` | `docs.yml` | a change to `docs/**`, `mkdocs.yml`, or `README.md` | The job `build` for a pull request, and the job `publish` for a push to `main` |
| `release` | `release.yml` | a tag that matches `v*` | A tested image in `ghcr.io`, and a GitHub Release |

The job `lint` runs `actionlint` on each workflow file.

## Pipeline

```mermaid
flowchart LR
    tag[Tag v*] --> verify[verify: calls ci]
    verify --> build[build: image with labels]
    build --> smoke[smoke: PostgreSQL, migrate, healthz, login]
    smoke --> publish[publish: push to ghcr.io]
    publish --> release[release: GitHub Release]
```

- `publish` runs only after `smoke` passes, so no untested image reaches the registry.
- A tag without a hyphen also gets the image tag `latest`.
- A tag with a hyphen, such as `v0.2.0-rc1`, makes a pre-release.
- The image tag comes from `github.ref_name` through an environment variable and never from user text.
- No job publishes from a pull request.

## Steps for the owner of the repo

The owner does three steps in the repo configuration before the first release.
They are in the [runbook](../ops/runbook.md#set-up-the-github-repo).

## Make a release

1. Set `version` in `pyproject.toml` and add its entry to `CHANGELOG.md`.
2. Merge the change into `main`.
3. Push a tag, for example `git tag v0.2.0-rc1` and then `git push origin v0.2.0-rc1`.
4. Read the run of `release` in the Actions tab.
