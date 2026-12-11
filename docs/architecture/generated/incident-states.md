<!-- Written by `manage.py export_diagrams`. Do not edit by hand. -->

```mermaid
stateDiagram-v2
    [*] --> REPORTED
    REPORTED --> UNDER_INVESTIGATION: CaseCountKnown, CommonMealsKnown, SampleStatusRecorded
    REPORTED --> FALSE_ALARM: FalseAlarmReasonGiven
    UNDER_INVESTIGATION --> CONTAINED: HasHold
    UNDER_INVESTIGATION --> FALSE_ALARM: FalseAlarmReasonGiven
    CONTAINED --> RESOLVED: CauseRecorded, CorrectiveActionsRecorded, LabEvidenceAttached
    RESOLVED --> DOCUMENTED: CauseRecorded, CorrectiveActionsRecorded, HasEvidence, HasNotification
    DOCUMENTED --> [*]
    FALSE_ALARM --> [*]
```
