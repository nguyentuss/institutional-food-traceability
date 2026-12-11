# KitchenTrace Respond: improvement plan

Repo: `~/Downloads/institutional-food-traceability`, commit `feab4c8`, remote `github.com/nguyentuss/institutional-food-traceability`.
Plan date: 2026-12-11.

## Goal

The goal is a KitchenTrace Respond that a team can run, change, and trust.
The work covers system design, documents with Mermaid diagrams, authentication, security, object-oriented structure, tests, CI/CD, and UI/UX.

The plan keeps the product idea and the Django stack.
It replaces most of the code structure, because the repo holds one commit and no deployment depends on it.
The work lands as 20 pull requests (PRs), and each PR ends in a result that you can test.

This page gives the reasons and the design.
`README.md` in this folder lists the spec file of each PR, and `contracts.md` holds the shared names and signatures.

## What the repo is today

KitchenTrace Respond is a Django 5 web application for one catering operation in Vietnam.
Staff record deliveries, lots, preparation batches, meals, and serving sessions.
After a suspected food safety incident, a manager traces a suspect lot forward to the people who ate it.
The manager can also trace a serving session back to its suppliers.
The application then tracks hold orders, notifications, evidence, and a report for the authority.

Each link carries a provenance state, which says how sure the record is.
The six states are CONFIRMED, PROBABLE, UNCERTAIN, MISSING, CONFLICTING, and OUTDATED.
A missing link shows as a gap and never disappears from a trace.

The repo holds 116 files and about 6,000 lines in five Django apps: `accounts`, `operations`, `trace`, `incidents`, and `evidence`.
Templates render on the server.
The repo holds no CI pipeline, no release pipeline, and no diagram.

## Baseline

I measured these numbers on commit `feab4c8` with Python 3.12 and Django 5.2.

| Measure | Value |
| --- | --- |
| Tests | 23 pass in 18.5 s |
| Line coverage | 80% total, `incidents/views.py` 23%, `trace/views.py` 51% |
| `manage.py check --deploy` with `DEBUG=0` | 5 security warnings |
| Clean install from `requirements.txt` | fails with `fields.E210`, because Pillow is missing |
| Ruff with its default rules | 89 findings, and 8 are blind `except` blocks |
| Forward trace on the seed data | 14 SQL queries for 51 hops |
| `GET /trace/` | 70 SQL queries, 65,558 bytes |
| `GET /exceptions/` | 33 SQL queries |
| Inline CSS in each page | 11,380 bytes |
| Hardcoded `href="/..."` links | 56, with zero `{% url %}` tags |
| State names as bare strings | 210 places in views and templates |

## Defects found

A throwaway test reproduced each defect from B1 to B9. B10 to B13 come from a search of the code.

| Id | Defect | Location | Fixed in |
| --- | --- | --- | --- |
| B1 | The incident workspace and the incident trace page fail with `TemplateSyntaxError`. A stray `{% endwith %}` is the cause. | `templates/incidents/detail.html:1`, `templates/incidents/trace.html:1` | PR-02 |
| B2 | A user of organization B read lot, batch, meal, and session names of organization A in the report CSV. | `incidents/views.py:54`, `trace/engine.py:18` | PR-07, PR-09 |
| B3 | The sample form lists meals and batches of other organizations. | `operations/views.py:211` | PR-08 |
| B4 | Logout returns 405. The link sends GET, and Django 5 accepts POST only. | `templates/base.html:211` | PR-02 |
| B5 | The duplicate delivery test compares a UTC date with a local date. At 06:10 Vietnam time, the application set no duplicate flag. | `operations/views.py:59` | PR-07 |
| B6 | Text in a number field or a date field raises an unhandled exception. | `incidents/views.py:50`, `incidents/views.py:218` | PR-07 |
| B7 | A GET request from the read-only role changes a hold to ESCALATED. | `incidents/views.py:28` | PR-10 |
| B8 | A confirmed hold does not block the lot. The lot went into a new batch. | `incidents/models.py:32`, `operations/views.py:145` | PR-10 |
| B9 | `requirements.txt` lacks Pillow, so the README run steps fail. | `requirements.txt` | PR-01 |
| B10 | Three parts have no production caller: the provenance state machine, `incidents/permissions.py`, and the htmx script. | `trace/provenance.py`, `templates/base.html:8` | PR-03, PR-12 |
| B11 | README and five docs pages show literal `→` text. 20 files hold such escapes. | `README.md`, `docs/*.md` | PR-03 |
| B12 | `docs/IMPLEMENTATION_PLAN.md` points to a file that is not in the repo. | `docs/IMPLEMENTATION_PLAN.md` | PR-03 |
| B13 | No screen creates a meal or links a batch to a meal. Only the seed commands do this, so a trace of user data stops at the batch. | `operations/views.py:123`, `operations/forms.py` | PR-08 |

These risks come from code reading only.

- Evidence uploads accept any file type and any size (`evidence/views.py:36`).
- If `DEBUG=1`, the application serves uploaded files without login. In other modes, it serves no uploaded file (`config/urls.py:16`).
- The audit log is append-only by convention. Any code can update or delete an `AuditEntry`.
- The Docker image runs the Django development server as root (`Dockerfile:8`).
- The default configuration turns `DEBUG` on, allows all hosts, and holds a fallback secret key (`config/settings.py:9`).
- Login has no attempt limit, and a user cannot change a password.
- `trace/engine.py` and `trace/tree.py` implement the same traversal twice, each with its own provenance rules.
- The seven exception queries exist three times (`operations/views.py:229`, `trace/views.py:40`, `evaluate.py:43`).
- The app name `trace` hides the Python standard library module `trace`.
- An incident manager gets 403 on the delivery list, because list pages use the create permission.
- Three forms ask the user to type database IDs with commas between them.

## Target design

### Architecture

The code moves into one package, `kitchentrace`, with four layers.
Views and forms handle HTTP only.
Services hold one use case each.
Domain classes hold the rules and know nothing about HTTP.
Models hold the data and the tenant filter, which is the rule that a user sees one organization only.

```mermaid
flowchart TB
  subgraph Web["Web layer"]
    V["Class-based views"]
    F["Forms"]
    T["Templates, static CSS and JS, htmx"]
  end
  subgraph App["Application layer"]
    S["Services"]
    P["Policy"]
    A["AuditLog"]
  end
  subgraph Domain["Domain layer"]
    W["Workflows and guards"]
    L["LineageGraph and ProvenanceRules"]
    E["Enums"]
  end
  subgraph Data["Data layer"]
    M["Models and tenant querysets"]
    DB[("PostgreSQL")]
    FS[("Evidence files")]
  end
  V --> P
  V --> F
  V --> T
  F --> S
  S --> W
  S --> L
  S --> A
  S --> M
  L --> M
  A --> M
  M --> DB
  S --> FS
```

### Object model

| Package | Classes | Purpose |
| --- | --- | --- |
| `core` | `TenantModel`, `TenantQuerySet`, `Permission`, `Policy`, `PolicyRequiredMixin`, `TenantFormMixin` | One tenant filter and one permission table for the whole application |
| `accounts` | `User`, `Organization`, `Membership`, `Role` | A custom user model and the roles |
| `operations` | `ReceivingService`, `BatchService`, `SessionService`, `SampleService`, `ExceptionQueue` | The capture use cases, and one home for the seven exception queries |
| `lineage` | `Node`, `Edge`, `LineageGraph`, `LineageGraphBuilder`, `ProvenanceRules`, `ProvenanceMachine`, `TraceService`, `TraceResult`, `HopTable`, `TreeLayout` | One traversal, one rule set, and two presenters |
| `incidents` | `IncidentWorkflow`, `HoldWorkflow`, `Guard`, `IncidentService`, `HoldService`, `NotificationService`, `Notifier`, `SimulatedNotifier` | State machines that can list the unmet requirements of each step |
| `evidence` | `AuditLog`, `validate_upload`, `DossierBuilder` | One audit writer, safe file storage, and a report with a digest |

Enums replace `config/literals.py` and the 210 bare strings.
The enums are `Role`, `Provenance`, `IncidentState`, `HoldState`, `Audience`, `EvidenceKind`, `LotStatus`, and `DeliveryState`.

### Security model

- Tenant isolation is a property of the structure. Each service takes the organization as an argument, and each query starts from `for_org`.
- One generated test sends each URL to a user of a second organization and expects 404.
- Each POST passes through a Django form. No view reads `request.POST` directly.
- The read-only role cannot send POST, PUT, PATCH, or DELETE. No GET request changes state.
- The audit log refuses update and delete. Each entry stores the hash of the entry before it.
- Uploads accept JPEG, PNG, and PDF up to a size limit. A view with the tenant rule serves each file.
- The production configuration refuses to start without `SECRET_KEY` and `ALLOWED_HOSTS`.
- A Content Security Policy (a browser rule that blocks unapproved scripts) allows no inline script and no CDN.
- Login uses Argon2 hashes, a 12-character minimum, a lockout after five failures, and a 30-minute idle limit.

### Tests

- Unit tests cover the domain layer without HTTP: provenance rules, workflows, guards, and the graph builder.
- Service tests cover each use case with model factories from `factory_boy`.
- A generated matrix test covers each URL, each role, and each method from the `Policy` table.
- A property test (a test with many generated inputs) proves that forward and backward traces agree.
- A template test compiles each template, and a smoke test opens each page. These two tests find B1.
- One browser test with Playwright walks the full flow from delivery to report.
- The coverage gate starts at 80% in PR-01 and rises to 90% lines and 80% branches in PR-18.

### CI/CD

GitHub Actions runs three workflows.

| Workflow | Trigger | Jobs |
| --- | --- | --- |
| `ci.yml` | each PR | ruff lint and format, mypy, `manage.py check --deploy`, `makemigrations --check`, pytest on PostgreSQL with the coverage gate, browser test, Docker build, `pip-audit`, `gitleaks` |
| `docs.yml` | each PR and each merge to `main` | strict MkDocs build, a render of each Mermaid block, a drift test for generated diagrams, publish to GitHub Pages on merge |
| `release.yml` | tag `v*` | build the image, run the tests against the image, push to GHCR, create a GitHub Release from the changelog |

### Documents and diagrams

GitHub renders Mermaid in Markdown, and the MkDocs site renders the same files.
The repo generates the state diagrams and the permission matrix from the code, so these pages cannot drift.

| Diagram | Mermaid type | Page | PR |
| --- | --- | --- | --- |
| Food flow | `flowchart` | `docs/product/overview.md` | PR-04 |
| Actors and roles (the user diagram) | `flowchart` | `docs/product/actors-and-use-cases.md` | PR-04 |
| Use cases UC1 to UC9 with the system border | `flowchart` with a `subgraph` | `docs/product/actors-and-use-cases.md` | PR-04 |
| User journeys: normal day, and incident | `sequenceDiagram` | `docs/product/user-journeys.md` | PR-04 |
| System context | `flowchart` | `docs/architecture/overview.md` | PR-19 |
| Layers and packages | `flowchart` | `docs/architecture/overview.md` | PR-19 |
| Entities and relations | `erDiagram` | `docs/architecture/domain-model.md` | PR-19 |
| Services, workflows, and lineage classes | `classDiagram` | `docs/architecture/domain-model.md` | PR-19 |
| One trace request | `sequenceDiagram` | `docs/architecture/lineage.md` | PR-19 |
| Incident, hold, and provenance states | `stateDiagram-v2`, generated | `docs/architecture/workflows.md` | PR-19 |
| Containers and volumes | `flowchart` | `docs/architecture/deployment.md` | PR-19 |
| Login with the second factor | `sequenceDiagram` | `docs/security/auth-and-roles.md` | PR-19 |
| Permission matrix | table, generated | `docs/security/auth-and-roles.md` | PR-19 |
| Trust borders | `flowchart` | `docs/security/threat-model.md` | PR-15 |
| CI/CD pipeline | `flowchart` | `docs/dev/ci-cd.md` | PR-20 |

### UI/UX

- Pickers replace each field that asks for a database ID.
- Delivery lines become rows with product suggestions, a unit list, a reject reason, and a photo.
- The home page depends on the role. Kitchen roles see capture actions, and managers see incidents, overdue holds, and exceptions.
- The incident workspace shows the state, the unmet requirements, and one next action.
- One action creates holds for the full scope of a trace.
- Each exception row gets a resolve action. Today the page only lists the problems.
- CSS and JavaScript move to static files, and the repo holds its own copy of htmx.
- Text moves to translation catalogs, with Vietnamese as the default and English as the second language.
- Each page works at 360 px width, with 44 px touch targets and keyboard access.

## Questions for you

Each question has a default, and the plan uses the default until you change it.

| Id | Question | Default | Other choice | Affects |
| --- | --- | --- | --- | --- |
| Q1 | Where does the repo live? | Move it to `~/Desktop/Work/institutional-food-traceability` | Keep it in `~/Downloads` | All PRs |
| Q2 | Which database? | PostgreSQL in production and CI, SQLite for a quick local start | SQLite only | PR-05, PR-15 |
| Q3 | Is a second login factor necessary? | A one-time code from an authenticator app, required for `ORG_ADMIN` and optional for other roles | Password only | PR-13 |
| Q4 | Where does a release go? | An image in GHCR, a production compose file, and a runbook | A deploy job for a host that you name | PR-20 |
| Q5 | Can the work reset the migrations? | Yes, because no deployment holds real data | Keep the migrations and add new ones | PR-05 to PR-07 |
| Q6 | Where do the documents publish? | MkDocs Material on GitHub Pages | Markdown on GitHub only | PR-04, PR-19 |
| Q7 | Which license? | No license file until you choose one | MIT or Apache-2.0 | PR-20 |

The plan leaves out a REST API, a single-page frontend, an offline mode, and real SMS or Zalo delivery.
The product documents list no user need for these four items.

## PR order and dependencies

```mermaid
flowchart LR
  PR01["PR-01 tooling-ci"] --> PR02["PR-02 smoke-fixes"] --> PR03["PR-03 subtract"]
  PR03 --> PR04["PR-04 docs-product"]
  PR03 --> PR05["PR-05 package-layout"] --> PR06["PR-06 enums-tenant-user"] --> PR07["PR-07 domain-model"] --> PR08["PR-08 policy-views-forms"]
  PR08 --> PR09["PR-09 lineage-graph"] --> PR10["PR-10 workflows"] --> PR11["PR-11 audit-evidence"] --> PR12["PR-12 provenance-exceptions"]
  PR08 --> PR13["PR-13 auth"]
  PR12 --> PR14["PR-14 ui-foundation"]
  PR13 --> PR14
  PR14 --> PR15["PR-15 prod-hardening"]
  PR14 --> PR16["PR-16 capture-ux"]
  PR14 --> PR17["PR-17 incident-ux"]
  PR15 --> PR18["PR-18 e2e-gates"]
  PR16 --> PR18
  PR17 --> PR18
  PR12 --> PR19["PR-19 docs-architecture"]
  PR13 --> PR19
  PR18 --> PR20["PR-20 release"]
  PR19 --> PR20
```

| PR | Depends on | Can run beside | Your review before merge |
| --- | --- | --- | --- |
| PR-01 tooling-ci | none | none | no |
| PR-02 smoke-fixes | PR-01 | none | no |
| PR-03 subtract | PR-02 | none | no |
| PR-04 docs-product | PR-03 | PR-05 to PR-18 | no |
| PR-05 package-layout | PR-03 | PR-04 | no |
| PR-06 enums-tenant-user | PR-05 | PR-04 | no |
| PR-07 domain-model | PR-06 | PR-04 | no |
| PR-08 policy-views-forms | PR-07 | PR-04 | no |
| PR-09 lineage-graph | PR-08 | PR-04, PR-13 | no |
| PR-10 workflows | PR-09 | PR-04, PR-13 | no |
| PR-11 audit-evidence | PR-10 | PR-04, PR-13 | no |
| PR-12 provenance-exceptions | PR-11 | PR-04, PR-13 | yes |
| PR-13 auth | PR-08 | PR-09 to PR-12 | yes |
| PR-14 ui-foundation | PR-12, PR-13 | PR-19 | yes |
| PR-15 prod-hardening | PR-14 | PR-16, PR-17, PR-19 | no |
| PR-16 capture-ux | PR-14 | PR-15, PR-17, PR-19 | yes |
| PR-17 incident-ux | PR-14 | PR-15, PR-16, PR-19 | yes |
| PR-18 e2e-gates | PR-15, PR-16, PR-17 | PR-19 | no |
| PR-19 docs-architecture | PR-12, PR-13 | PR-14 to PR-18 | no |
| PR-20 release | PR-18, PR-19 | none | no |

## PR specs

One spec file in this folder describes each PR, from `pr-01-tooling-ci.md` to `pr-20-release.md`.
Each spec gives the files, the target names, the steps, the tests, and the proof of the PR.
`conventions.md` gives the rules for all PRs.

## Not proven

- I did not open the application in a browser. The page defects come from the Django test client and a template compile.
- I did not build the Docker image or start the compose file.
- The upload, audit, and Docker risks come from code reading and not from a run.
- No person timed the capture forms, so the 3-minute target has no baseline.
- The ruff count depends on the default rules of the installed ruff version.
- I read only the user stories and the use cases of the 334-line research document.
- I do not know the GitHub repo configuration, for example its visibility and whether Actions is on.

## Rules for the work

`conventions.md` in this folder holds the rules for branches, commits, code, tests, and proof.
