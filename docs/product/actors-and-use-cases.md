# Actors and use cases

## Actors

The application has seven roles.
Three outside parties get notifications, but they never log in.

```mermaid
flowchart TB
  subgraph Internal["Roles with a login"]
    KS(["KITCHEN_STAFF"])
    SK(["STOREKEEPER"])
    SM(["SITE_MANAGER"])
    FSM(["FOOD_SERVICE_MANAGER"])
    IM(["INCIDENT_MANAGER"])
    AR(["AUTHORITY_READONLY"])
    OA(["ORG_ADMIN"])
  end
  subgraph Outside["Parties that get notifications"]
    SUP(["Supplier"])
    AUTH(["Authority"])
    GR(["Group representatives"])
  end
  IM --> SUP
  IM --> AUTH
  IM --> GR
```

`AUTHORITY_READONLY` has no right to send a POST request.
`ORG_ADMIN` manages users.
The full permission matrix is in [Authentication and roles](../security/auth-and-roles.md).

## Use cases

Mermaid has no use case diagram type.
The diagram draws each actor as a stadium node and each use case as a circle inside the system box.

```mermaid
flowchart LR
  KS(["KITCHEN_STAFF"])
  SK(["STOREKEEPER"])
  SM(["SITE_MANAGER"])
  IM(["INCIDENT_MANAGER"])
  FSM(["FOOD_SERVICE_MANAGER"])
  ANY(["Each internal role"])
  subgraph System["KitchenTrace Respond"]
    UC1(("UC1 Log receiving"))
    UC2(("UC2 Log preparation batch"))
    UC3(("UC3 Bind meal, session, and samples"))
    UC4(("UC4 Report suspicion"))
    UC5(("UC5 Run forward and backward trace"))
    UC6(("UC6 Place and close holds"))
    UC7(("UC7 Notify audiences"))
    UC8(("UC8 Compile authority report"))
    UC9(("UC9 Record rejection, substitution, or transfer"))
  end
  KS --> UC1
  SK --> UC1
  KS --> UC2
  KS --> UC3
  SM --> UC3
  ANY --> UC4
  IM --> UC5
  IM --> UC6
  SK --> UC6
  SM --> UC6
  IM --> UC7
  FSM --> UC8
  KS --> UC9
  SK --> UC9
```

| Id | Name | Main actor |
| --- | --- | --- |
| UC1 | Log receiving | `KITCHEN_STAFF`, `STOREKEEPER` |
| UC2 | Log preparation batch | `KITCHEN_STAFF` |
| UC3 | Bind meal, session, and samples | `KITCHEN_STAFF`, `SITE_MANAGER` |
| UC4 | Report suspicion | each internal role |
| UC5 | Run forward and backward trace | `INCIDENT_MANAGER` |
| UC6 | Place and close holds | `INCIDENT_MANAGER`, then `STOREKEEPER` or `SITE_MANAGER` |
| UC7 | Notify audiences | `INCIDENT_MANAGER` |
| UC8 | Compile authority report | `FOOD_SERVICE_MANAGER` |
| UC9 | Record rejection, substitution, or transfer | `KITCHEN_STAFF`, `STOREKEEPER` |

## Details of each use case

### UC1 Log receiving

- Input: a delivery note or an invoice.
- Output: a delivery with its lot records, or an internal proxy lot.
- Exception path: if a fresh item has no lot code, the system creates an internal proxy lot and marks the link `MISSING`.
- Screen: `/receiving/new/` (`receiving_new`).

### UC2 Log preparation batch

- Input: the dish and the lots that were used.
- Output: the links from the lots to the batch.
- Exception path: if the cook forgot the entry, a late back-fill is marked as late and is at most `PROBABLE`.
- Screen: `/batches/new/` (`batch_new`).

### UC3 Bind meal, session, and samples

- Input: the batches, the roster list, and the headcount.
- Output: a session record and the sample bindings.
- Exception path: a session that has only a headcount gives an exposure at group level.
- Screens: `/sessions/new/` (`session_new`) and `/samples/new/` (`sample_new`).

### UC4 Report suspicion

- Input: a description of the symptom or of the source.
- Output: an incident in the state `REPORTED`.
- Exception path: a duplicate report is merged, and does not start a second incident.
- Screen: `/incidents/new/` (`incident_new`).

### UC5 Run forward and backward trace

- Input: a suspect lot, or a meal, or a session.
- Output: the exposure scope, with the provenance of each link.
- Exception path: a missing link becomes an entry in the exception list.
- Screens: `/trace/` (`trace_explorer`) and `/incidents/<int:pk>/trace/` (`incident_trace`).

### UC6 Place and close holds

- Input: the scope from UC5.
- Output: holds in the state `CONFIRMED`, with a photo or an acknowledgement.
- Exception path: if a hold is not `CONFIRMED` by its deadline, it moves to `ESCALATED`.
- Screens: `/incidents/<int:pk>/holds/` (`incident_holds`), `/incidents/<int:pk>/holds/new/` (`hold_new`), and the action `hold_confirm`.
- Planned in PR-10: the release action `hold_release`.

### UC7 Notify audiences

- Input: the incident state and the template for each audience.
- Output: a logged send for each audience.
- Exception path: the state gate blocks an external notification before `UNDER_INVESTIGATION`.
- Screen: `/incidents/<int:pk>/notify/` (`incident_notify`).
- External sends are `SIMULATED`. The application sends no real message.

### UC8 Compile authority report

- Input: the evidence timeline.
- Output: the report dossier.
- Exception path: if a required attachment is missing, the checklist blocks the submission.
- Screen: `/incidents/<int:pk>/report/` (`incident_report`).

### UC9 Record rejection, substitution, or transfer

- Input: an observation at the dock or in the store.
- Output: an exception record that feeds the provenance states.
- Exception path: an unknown transfer stays `UNCERTAIN` and is never hidden.
- Screens: the rejection is a field of `/receiving/new/` (`receiving_new`), and the list of gaps is `/exceptions/` (`exceptions`).
- Planned in PR-12: the screens that settle a line, a duplicate, and a transfer.
