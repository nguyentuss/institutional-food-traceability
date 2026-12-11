# Domain model

This page lists the entities, how they relate, and the rules that keep the data honest.
The code is in `kitchentrace/*/models.py`.

## Entities and relations

Each entity except `Organization`, `User`, and `Membership` belongs to one organization.
A child row such as `BatchLotUse` takes its organization from its parent.

```mermaid
erDiagram
    Organization ||--o{ Membership : has
    User ||--o| Membership : has
    Supplier ||--o{ SupplierAlias : "known as"
    Supplier ||--o{ Delivery : sends
    Delivery ||--|{ DeliveryLine : holds
    Product ||--o{ DeliveryLine : "is in"
    DeliveryLine }o--o| Lot : creates
    Supplier ||--o{ Lot : supplies
    Product ||--o{ Lot : "is of"
    PreparationBatch ||--|{ BatchLotUse : uses
    Lot ||--o{ BatchLotUse : "goes into"
    Meal ||--o{ MealBatch : "is made from"
    PreparationBatch ||--o{ MealBatch : "goes into"
    ServingSession ||--o{ SessionMeal : serves
    Meal ||--o{ SessionMeal : "is served in"
    ServingLocation ||--o{ ServingSession : hosts
    Meal ||--o{ RetainedSample : "is kept as"
    Incident ||--o{ HoldAction : "is contained by"
    Incident ||--o{ Notification : sends
    Incident ||--o{ EvidenceItem : documents
    Incident ||--o{ AuditEntry : "is logged in"
    Incident }o--o{ Lot : suspects
    Incident }o--o{ Meal : "has in common"
    Incident }o--o{ ServingSession : "has in common"
    HoldAction }o--o| Lot : "scopes to"
    HoldAction }o--o| PreparationBatch : "scopes to"
    HoldAction }o--o| Meal : "scopes to"
```

## Classes of the workflow and the lineage

A service takes the organization and the acting user.
A workflow holds the legal steps, and a guard holds one rule of a step.
The lineage classes turn rows into a graph with no query in the assemble step.

```mermaid
classDiagram
    class TenantService {
        +org
        +actor
    }
    class IncidentService {
        +report()
        +transition()
    }
    class HoldService {
        +place()
        +confirm()
        +release()
        +escalate_overdue()
    }
    class NotificationService {
        +preview()
        +send()
    }
    class IncidentWorkflow {
        +TRANSITIONS
        +available()
        +unmet()
        +apply()
    }
    class HoldWorkflow {
        +SOURCES
        +can()
        +apply()
    }
    class Guard {
        <<protocol>>
        +unmet()
    }
    class ProvenanceMachine {
        +ALLOWED
        +REQUIRED_FIELDS
        +change()
    }
    class TraceService {
        +forward()
        +backward()
    }
    class LineageGraphBuilder {
        +forward()
        +backward()
    }
    class LineageGraph {
        +children()
        +parents()
        +gaps()
    }
    class ProvenanceRules
    TenantService <|-- IncidentService
    TenantService <|-- HoldService
    TenantService <|-- NotificationService
    IncidentService --> IncidentWorkflow
    HoldService --> HoldWorkflow
    IncidentWorkflow --> Guard
    TraceService --> LineageGraphBuilder
    LineageGraphBuilder --> LineageGraph
    LineageGraphBuilder --> ProvenanceRules
    ProvenanceRules ..> ProvenanceMachine : uses the same states
```

## The tenant rule

- Each tenant model has an `org` field and the queryset method `for_org(org)`.
- `SameOrgMixin.save()` refuses a row that links two organizations, with the error `CrossOrgLink`.
- A user has one membership, so a user belongs to one organization.
- The decision is in [ADR 0003](../adr/0003-custom-user-one-membership.md).

## Rules of the data

- If a lot has no supplier code, it has a proxy code, and the trace shows it as `MISSING`.
- A sample with no link to a batch or a session is an exception, and the exceptions page lists it.
- If a batch is entered late, its links are at most `PROBABLE`.
- If the headcount and the roster count differ by more than 5 people or 5 percent, the larger of the two, the session is a mismatch.
- If two values conflict, the record keeps both values and the state `CONFLICTING`.
- A correction does not overwrite a record. Evidence has a `supersedes` link, and a provenance change has its own row in `ProvenanceChange`.
- If a hold is not confirmed after its deadline, the command `escalate_overdue_holds` moves it to `ESCALATED`.

The six provenance states and their legal changes are in [Workflows](workflows.md).
