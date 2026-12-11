# User Diagram — KitchenTrace Respond

Derived from the code: roles in `config/literals.py`, permissions in
`accounts/permissions.py` (`MATRIX`), enforced by `@require(action)` in each view,
incident gates in `incidents/transitions.py`.

## 1. Who does what (primary responsibilities)

Edges show each role's main job. Many roles can do more than shown;
the exact permissions are in the table in section 3.

```mermaid
flowchart LR
    classDef role fill:#fff,stroke:#333,stroke-width:2px,font-weight:bold
    classDef cap fill:#fdf2ff,stroke:#c77dd7
    classDef inc fill:#fff4e6,stroke:#e8590c
    classDef ro fill:#e7f5ff,stroke:#1c7ed6
    classDef adm fill:#ebfbee,stroke:#2f9e44

    KS(["👩‍🍳 Kitchen staff"]):::role --> KSj["Receive deliveries<br/>Record prep batches<br/>Record serving sessions<br/>Log retained samples<br/>Report incident · Confirm hold"]:::cap
    SK(["📦 Storekeeper"]):::role --> SKj["Receive deliveries (06:10 rush)<br/>Review data gaps /exceptions<br/>Confirm hold with photo/ack"]:::cap
    SM(["🏫 Site / shift manager"]):::role --> SMj["Record sessions + headcount<br/>Report incident<br/>Execute + confirm holds<br/>Read dossier"]:::cap
    FSM(["🧑‍💼 Food-service manager"]):::role --> FSMj["Everything except user admin:<br/>capture, trace, incident states,<br/>holds, notifications, dossier"]:::inc
    IM(["🚨 Incident manager"]):::role --> IMj["Run forward / backward trace<br/>Advance incident state<br/>Create holds · Send notifications<br/>Upload evidence · Compile dossier<br/>(no daily capture)"]:::inc
    AU(["🏛️ Authority inspector"]):::role -. "GET only" .-> AUj["View trace + incidents<br/>View evidence<br/>View dossier + audit log"]:::ro
    OA(["⚙️ Org admin"]):::role --> OAj["Manage users, memberships, roles<br/>(Django admin)<br/>+ every other action in MATRIX"]:::adm
```

Colour key: purple = daily capture, orange = incident response,
blue = read-only, green = administration.

## 2. Incident flow across users

```mermaid
sequenceDiagram
    actor KS as Kitchen staff / Site manager
    actor IM as Incident or food-service manager
    actor SK as Storekeeper / Site manager
    actor AU as Authority (read-only)
    participant APP as KitchenTrace

    Note over KS,APP: Normal day: receive → batch → session → sample
    KS->>APP: Report incident (REPORTED)
    IM->>APP: Add cases, common meals, sample note
    IM->>APP: Move to UNDER_INVESTIGATION
    IM->>APP: Run forward/backward trace
    IM->>APP: Create holds on suspect lots/batches
    APP-->>SK: Hold assigned (overdue → ESCALATED)
    SK->>APP: Confirm hold with photo or ack
    IM->>APP: Move to CONTAINED (needs ≥1 hold)
    IM->>APP: Notify SITE / SUPPLIER / AUTHORITY / GROUP_REPS<br/>(external notify blocked while REPORTED)
    IM->>APP: Upload lab docs, set cause + corrective actions
    IM->>APP: Move to RESOLVED, then DOCUMENTED (dossier checklist)
    AU->>APP: Read dossier, evidence, audit log
```

## 3. Exact permission matrix

✅ = allowed by `accounts/permissions.py`. `AUTHORITY_READONLY` is also blocked from
every POST by the `@require` decorator.

| Action (`MATRIX` key) | Kitchen staff | Storekeeper | Site mgr | Food-service mgr | Incident mgr | Authority | Org admin |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| `receiving.create` — receive delivery | ✅ | ✅ | ✅ | ✅ |   |   | ✅ |
| `batch.create` — prep batch | ✅ | ✅ |   | ✅ |   |   | ✅ |
| `session.create` — serving session | ✅ | ✅ | ✅ | ✅ |   |   | ✅ |
| `sample.create` — retained sample | ✅ | ✅ |   | ✅ |   |   | ✅ |
| `exceptions.view` — data gaps |   | ✅ | ✅ | ✅ | ✅ |   | ✅ |
| `trace.view` — trace + incident list/detail/holds | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `incident.create` | ✅ | ✅ | ✅ | ✅ | ✅ |   | ✅ |
| `incident.transition` |   |   |   | ✅ | ✅ |   | ✅ |
| `hold.manage` — create hold |   |   |   | ✅ | ✅ |   | ✅ |
| `hold.confirm` | ✅ | ✅ | ✅ | ✅ | ✅ |   | ✅ |
| `notify.send` |   |   |   | ✅ | ✅ |   | ✅ |
| `evidence.view` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `evidence.create` | ✅ | ✅ | ✅ | ✅ | ✅ |   | ✅ |
| `report.view` — dossier + audit log |   |   | ✅ | ✅ | ✅ | ✅ | ✅ |
| `admin.manage` |   |   |   |   |   |   | ✅ |
