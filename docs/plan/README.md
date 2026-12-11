# KitchenTrace Respond: implementation plan for coding agents

This folder tells a coding agent what to build, in which order, and how to prove each step.
One spec file describes one pull request (PR).
An agent needs no other source than this folder and the repo.

## Files

| File | Content |
| --- | --- |
| `overview.md` | The goal, the baseline numbers, defects B1 to B12, the target design, and the PR order |
| `conventions.md` | The rules for branches, commits, code, tests, documents, and the proof of each PR |
| `contracts.md` | The target layout, names, signatures, tables, and environment variables that all PRs share |
| `pr-01-tooling-ci.md` to `pr-20-release.md` | One spec for each PR |

## How an agent uses this folder

1. Read `conventions.md` and `contracts.md` in full.
2. Open the spec of the first PR in the status table that is not done.
3. Make sure that each PR in its `Depends on` line is in `main`.
4. Follow the `Steps` section in order.
5. Run each command in the `Proof` section, and compare the output with the pass rule.
6. Write the PR description as `conventions.md` says.
7. Mark the PR as done in the status table of this file.

A spec gives exact paths, names, and signatures.
The agent writes the function bodies.
If the code in the repo conflicts with a spec, the agent stops and asks the user.

## Kickoff prompt

Paste this prompt into a coding agent session that runs in the repo.
Replace `NN` and `<name>` with the PR to build.

```text
Read docs/plan/README.md, docs/plan/conventions.md, and docs/plan/contracts.md.
Then implement the spec docs/plan/pr-NN-<name>.md.
Follow its steps in order. Do not do work that belongs to a later PR.
Stop and ask me if a step conflicts with the code that you find.
At the end, report the output of each proof command.
```

Before PR-01, this folder is at `~/Desktop/Work/reports/kitchentrace-plan/`.
PR-01 copies it into the repo as `docs/plan/`.

## Status

| PR | Spec | Depends on | User review before merge | Done |
| --- | --- | --- | --- | --- |
| PR-01 | `pr-01-tooling-ci.md` | none | no | yes |
| PR-02 | `pr-02-smoke-fixes.md` | PR-01 | no | yes |
| PR-03 | `pr-03-subtract.md` | PR-02 | no | yes |
| PR-04 | `pr-04-docs-product.md` | PR-03 | no | yes |
| PR-05 | `pr-05-package-layout.md` | PR-03 | no | yes |
| PR-06 | `pr-06-enums-tenant-user.md` | PR-05 | no | yes |
| PR-07 | `pr-07-domain-model.md` | PR-06 | no | yes |
| PR-08 | `pr-08-policy-views-forms.md` | PR-07 | no | yes |
| PR-09 | `pr-09-lineage-graph.md` | PR-08 | no | yes |
| PR-10 | `pr-10-workflows.md` | PR-09 | no | yes |
| PR-11 | `pr-11-audit-evidence.md` | PR-10 | no | yes |
| PR-12 | `pr-12-provenance-exceptions.md` | PR-11 | yes | yes |
| PR-13 | `pr-13-auth.md` | PR-08 | yes | yes |
| PR-14 | `pr-14-ui-foundation.md` | PR-12, PR-13 | yes | yes |
| PR-15 | `pr-15-prod-hardening.md` | PR-14 | no | yes |
| PR-16 | `pr-16-capture-ux.md` | PR-14 | yes | yes |
| PR-17 | `pr-17-incident-ux.md` | PR-14 | yes | yes |
| PR-18 | `pr-18-e2e-gates.md` | PR-15, PR-16, PR-17 | no | yes |
| PR-19 | `pr-19-docs-architecture.md` | PR-12, PR-13 | no | yes |
| PR-20 | `pr-20-release.md` | PR-18, PR-19 | no | yes |

PR-04 can run beside PR-05 to PR-18, because it edits documents only.
PR-13 can run beside PR-09 to PR-12, because it edits the `accounts` package only.
PR-15, PR-16, and PR-17 can run beside each other.
PR-19 can run beside PR-14 to PR-18.
All other PRs run in table order.

## Defaults in force

The specs use these answers to the questions in `overview.md`.
If the user changes an answer, edit the specs in the last column first.

| Question | Answer in the specs | Specs to edit |
| --- | --- | --- |
| Q1 repo location | The repo path is `~/Downloads/institutional-food-traceability` until the user moves it | none, because the specs use paths inside the repo |
| Q2 database | PostgreSQL in production and CI, SQLite for a local start | PR-05, PR-15 |
| Q3 second factor | A one-time code is required for `ORG_ADMIN` and optional for other roles | PR-13 |
| Q4 release target | An image in GHCR, a production compose file, and a runbook | PR-20 |
| Q5 migration reset | PR-06 and PR-07 create the migrations again from zero | PR-06, PR-07 |
| Q6 document site | MkDocs Material on GitHub Pages | PR-04, PR-19 |
| Q7 license | No license file | PR-20 |
