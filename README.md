# KitchenTrace Respond

KitchenTrace Respond is a web application for one institutional kitchen in Vietnam.
It records which lots went into which meals and sessions, and it helps the kitchen to trace, hold, notify, and report after a suspected food safety event.

![The home page of KitchenTrace Respond](docs/assets/home.png)

## Quick start

Run each command from the repo root.

1. `uv run python manage.py migrate`
2. `uv run python manage.py seed_demo --seed 42`
3. `uv run python manage.py seed_incident`
4. `uv run python manage.py runserver`
5. Open `http://127.0.0.1:8000/` in a browser.

If you have not installed the packages, run `uv sync` first.
To run the tests, use `uv run pytest`.

## First user of a new server

A new database has no user.
Run `uv run python manage.py create_org_admin --org "Name" --username name` to create an organization and its first `ORG_ADMIN` user.
The command prints a temporary password one time, and the user must change it at the first login.
A user of the role `ORG_ADMIN` must set up a one-time code before the first page.
The variable `KT_OTP_REQUIRED_ROLES` lists the roles that need it, and `KT_SESSION_IDLE_SECONDS` sets the idle limit.

## Demo script

Sign in as `demo_kitchen_staff` for steps 1 to 4, and then change the user as the step says.

1. Open `/receiving/` and read the list of deliveries.
2. Open `/receiving/new/` and see how a delivery with a rejected line is entered.
3. Open `/batches/` and see the lots that each batch used.
4. Open `/sessions/` and see the headcount of each session.
5. Sign in as `demo_incident_manager` and open `/incidents/`.
6. Open the demo incident, which has the id 1.
7. Open the trace of the incident and read the provenance of each link.
8. Open the holds of the incident and read the state of each hold.
9. Open the notifications of the incident. External sends are `SIMULATED`.
10. Sign in as `demo_food_service_manager` and open the report of the incident.

## Demo users

The seed creates one user for each role.
The password is in `kitchentrace/operations/management/commands/seed_demo.py`.

| User name | Role |
| --- | --- |
| `demo_kitchen_staff` | `KITCHEN_STAFF` |
| `demo_storekeeper` | `STOREKEEPER` |
| `demo_site_manager` | `SITE_MANAGER` |
| `demo_food_service_manager` | `FOOD_SERVICE_MANAGER` |
| `demo_incident_manager` | `INCIDENT_MANAGER` |
| `demo_authority_readonly` | `AUTHORITY_READONLY` |
| `demo_org_admin` | `ORG_ADMIN` |

## Documents

- [Home page of the documents](docs/index.md)
- [Product overview](docs/product/overview.md)
- [Actors and use cases](docs/product/actors-and-use-cases.md)
- [User journeys](docs/product/user-journeys.md)
- [Requirements](docs/product/requirements.md)
- [Architecture overview](docs/architecture/overview.md)
- [Domain model](docs/architecture/domain-model.md)
- [Lineage](docs/architecture/lineage.md)
- [Workflows](docs/architecture/workflows.md)
- [Deployment](docs/architecture/deployment.md)
- [Authentication and roles](docs/security/auth-and-roles.md)
- [Decision records](docs/adr/0001-server-pages-django-htmx.md)
- [Implementation plan](docs/plan/README.md)

To read the documents as a site, run `uv run --group docs mkdocs serve`.
