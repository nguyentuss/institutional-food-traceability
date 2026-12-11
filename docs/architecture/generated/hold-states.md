<!-- Written by `manage.py export_diagrams`. Do not edit by hand. -->

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> ASSIGNED: assignee set
    PENDING --> CONFIRMED
    ASSIGNED --> CONFIRMED
    ESCALATED --> CONFIRMED
    PENDING --> ESCALATED: deadline passed
    ASSIGNED --> ESCALATED: deadline passed
    PENDING --> RESOLVED
    ASSIGNED --> RESOLVED
    CONFIRMED --> RESOLVED
    ESCALATED --> RESOLVED
    RESOLVED --> [*]
```
