# User journeys

## Normal day

On a normal day the storekeeper, the cook, and the site manager record the food flow.
This journey covers UC1, UC2, and UC3.

```mermaid
sequenceDiagram
  actor SK as Storekeeper
  actor KS as Cook
  actor SM as Site manager
  participant KT as KitchenTrace Respond
  SK->>KT: UC1 Log the delivery, with the lots or a proxy lot
  KT-->>SK: Delivery saved, a missing lot code shows as a gap
  KS->>KT: UC2 Log the batch and the lots that it used
  KT-->>KS: Batch saved, a late entry is marked as late
  KS->>KT: UC3 Bind the meals and the samples to the session
  SM->>KT: UC3 Enter the headcount of the session
  KT-->>SM: Session saved, a roster mismatch is flagged
```

## Incident

An incident starts with a report and ends with the authority report.
This journey covers UC4 to UC8.

```mermaid
sequenceDiagram
  actor R as Reporter
  actor IM as Incident manager
  actor SK as Storekeeper
  actor FSM as Food service manager
  participant KT as KitchenTrace Respond
  R->>KT: UC4 Report the suspicion
  KT-->>IM: Incident in the state REPORTED
  IM->>KT: Move to UNDER_INVESTIGATION with cases, meals, and samples
  IM->>KT: UC5 Run the backward and forward trace
  KT-->>IM: Exposure scope with the provenance of each link
  IM->>KT: UC6 Place holds on lots and meals
  KT-->>SK: Hold task with a deadline
  SK->>KT: Close the hold step with a photo or an acknowledgement
  IM->>KT: UC7 Send the notifications that the state allows
  KT-->>IM: Send log, external sends are SIMULATED
  FSM->>KT: UC8 Compile the authority report
  KT-->>FSM: Report with each gap shown as MISSING
```
