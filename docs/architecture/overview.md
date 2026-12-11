# Architecture overview

This page shows how the system sits in its surroundings and how the code is split into layers.
The other pages in this folder go deeper into one topic each.

## System context

One institutional kitchen uses the application.
Staff in the kitchen and at the serving sites capture records, and the incident team reads the trace and reports.
A read-only inspector from an authority can read the same records.

```mermaid
flowchart LR
    staff[Kitchen and site staff] -->|HTTPS| proxy[TLS proxy]
    managers[Food service and incident managers] -->|HTTPS| proxy
    inspector[Authority inspector, read only] -->|HTTPS| proxy
    admin[Organization admin] -->|HTTPS| proxy
    proxy --> app[KitchenTrace Respond]
    app --> db[(PostgreSQL)]
    app --> files[(Private evidence files)]
    app -. simulated only .-> external[Supplier, authority, site, group representatives]
```

The application does not send a message to an outside party.
A notification to an external audience is recorded with the flag `simulated_external`.
The decision is in [ADR 0008](../adr/0008-simulated-notifications.md).
The deployment is in [Deployment](deployment.md).

## Layers and packages

Each request goes down through the layers and never up.
A view handles HTTP only.
A service holds one use case, takes the organization as an argument, and writes the audit entry.
A domain class imports nothing from `django.http` and nothing from a view module.

```mermaid
flowchart TB
    subgraph web[Web layer]
        urls[urls.py] --> views[views and forms]
        views --> templates[templates and static files]
    end
    subgraph app[Application layer]
        services[services]
        workflows[workflows and guards]
        lineage[lineage service and builder]
        dossier[dossier and audit log]
    end
    subgraph domain[Domain layer]
        models[models and tenant base]
        policy[policy table]
        rules[provenance rules and machine]
        lgraph[lineage graph]
        enums[enums and errors]
    end
    views --> policy
    views --> services
    views --> lineage
    services --> workflows
    services --> dossier
    services --> models
    lineage --> lgraph
    lineage --> rules
    lineage --> models
    workflows --> enums
    models --> enums
    models --> db[(Database)]
```

| Package | Role |
| --- | --- |
| `kitchentrace.core` | Enums, errors, the tenant base, the policy table, shared views and middleware |
| `kitchentrace.accounts` | The user, the organization, the membership, login, and user management |
| `kitchentrace.operations` | Receiving, batches, serving sessions, samples, and the seed commands |
| `kitchentrace.lineage` | The graph, the provenance rules and machine, and the trace views |
| `kitchentrace.incidents` | The incident and hold workflows, the notifications, and the guards |
| `kitchentrace.evidence` | Evidence files, the audit log, and the dossier |

## Rules between the layers

- Each query for tenant data starts from `for_org(org)`, so a user never reads another organization.
- Each permission is decided in one table, `POLICY`. A view names its permission and does not test a role.
- Each POST passes through a Django form, and then calls one service method.
- A service writes the audit entry in the same transaction as the change.
- A workflow sets the state on an object and does not save it. The service saves.

The reason for the package split is in [ADR 0002](../adr/0002-layered-package.md).
The entities are in [Domain model](domain-model.md).
