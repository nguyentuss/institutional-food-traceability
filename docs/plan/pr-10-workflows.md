# PR-10: incident and hold workflows

Goal: two workflow classes own each state change, a hold blocks its lot, and no GET request changes data.

| Item | Value |
| --- | --- |
| Branch | `pr-10-workflows` |
| Depends on | PR-09 |
| Defects closed | B7, B8 |
| User review before merge | no |

## Read first

- Sections 8 and 10 of `contracts.md`.
- `kitchentrace/incidents/transitions.py`, `kitchentrace/incidents/views.py`, and `kitchentrace/incidents/models.py`.
- `kitchentrace/operations/services.py`, method `BatchService.record_batch`.

## Present state

- `incident_list` and `incident_holds` call `maybe_escalate()` on a GET request, so a read-only user changes a hold.
- A hold with a lot leaves `Lot.status` unchanged, so the lot can go into a new batch.
- `check_transition` raises one text for the first failed rule. A page cannot show what a step still needs.
- The view saves the typed fields and the lab note before the guard runs. A blocked step leaves partial data.

## Files

| Path | Action | Notes |
| --- | --- | --- |
| `kitchentrace/incidents/workflow.py` | create | `Requirement`, `Transition`, `TransitionStatus`, `IncidentWorkflow`, `HoldWorkflow` |
| `kitchentrace/incidents/guards.py` | create | The ten guard classes of section 10 |
| `kitchentrace/incidents/services.py` | edit | `IncidentService.transition`, `HoldService`, `NotificationService` |
| `kitchentrace/incidents/notifiers.py` | create | `Notifier`, `SimulatedNotifier`, and the text templates |
| `kitchentrace/incidents/forms.py` | edit | New `HoldReleaseForm` with one field, `note` |
| `kitchentrace/incidents/views.py` | edit | The views call the services. New `HoldReleaseView` |
| `kitchentrace/incidents/urls.py` | edit | New name `hold_release` |
| `kitchentrace/incidents/management/commands/escalate_overdue_holds.py` | create | Calls `HoldService.escalate_overdue()` and prints the number |
| `kitchentrace/incidents/transitions.py` | delete | The workflow replaces it |
| `kitchentrace/incidents/models.py` | edit | Remove `maybe_escalate()` |
| `kitchentrace/operations/services.py`, `forms.py` | edit | The held lot rule |
| `kitchentrace/core/errors.py` | edit | `NotificationBlocked` |
| `templates/incidents/transition.html`, `holds.html`, `notify.html`, `detail.html` | edit | Show unmet requirements, the release form, and the overdue mark |
| `docker-compose.yml` | edit | A `scheduler` service that runs the command each 5 minutes |
| `tests/views/routes.py` | edit | One row for `hold_release` |

## Behavior

Incident transitions:

- `IncidentService.transition` runs in one transaction.
- It sets the given text fields, creates the `LAB` evidence item for a lab note, and calls `IncidentWorkflow.apply`.
- For a blocked step, the transaction rolls back, and the service raises `TransitionBlocked` with each unmet requirement.
- The view adds each requirement message to the form as an error, and returns 200 with the typed values.
- The audit action stays `incident <source>-><target>`.

Holds:

- `HoldService.place` creates the hold, sets the lot of the hold to `HELD`, and writes the audit entry `hold.create`.
- `HoldService.confirm` needs a note or a file. It sets `confirmed_by` and `confirmed_at`.
- `HoldService.release` needs a note, and sets the state `RESOLVED`.
- After a release, the lot returns to `AVAILABLE`, unless another hold in `OPEN` or `CONFIRMED` has the same lot.
- `BatchService.record_batch` raises `HeldLotError` for a held lot, and `BatchForm` offers no held lot.
- `HoldService.escalate_overdue` changes each overdue hold in `PENDING` or `ASSIGNED` to `ESCALATED`.
- It writes one audit entry `hold.escalated` for each such hold, with no actor.
- A second run finds no such hold, so it writes nothing.
- A page shows the word for overdue from `hold.is_overdue`, with no state change.

Notifications:

- `NotificationService.preview` returns the subject and the body for an audience and the present state.
- `NotificationService.send` raises `NotificationBlocked` for an external audience while the incident is in `REPORTED`.
- It stores the state at send time, calls the notifier, and writes the audit entry `notify.<AUDIENCE>`.
- `SimulatedNotifier` sets `simulated_external` for each of the four external audiences. The old code set it for two.
- Move the five text templates from the view into `notifiers.py`, and remove the stray `]` at the end of each subject.

```yaml
# docker-compose.yml
  scheduler:
    build: .
    env_file: [.env]
    command: sh -c "while true; do python manage.py escalate_overdue_holds; sleep 300; done"
    volumes: ["./db.sqlite3:/app/db.sqlite3"]
```

## Steps

1. Write the workflow tests and the guard tests. Make sure that they fail.
2. Write `workflow.py` and `guards.py`.
3. Write the service tests for the hold rules, the escalation, and the notification gate.
4. Write the three services and the notifier.
5. Add the held lot rule to `BatchService` and `BatchForm`.
6. Change the views and the templates. Remove the two escalation loops from the GET views.
7. Write the command and the compose service.
8. Delete `transitions.py` and `maybe_escalate()`, and port their old tests to the new classes.
9. Run the proof commands.

## Tests

| Test | File | Asserts |
| --- | --- | --- |
| `test_transition_table[source, target]` | `tests/unit/test_incident_workflow.py` | Of the 36 state pairs, the six pairs of section 10 are legal. Each other pair raises `IllegalTransition` |
| one test for each guard | same | The guard returns one requirement for the unmet case, and none after the fix |
| `test_available_lists_each_target_with_unmet` | same | In `REPORTED`, the result holds two targets, each with its unmet list |
| `test_notify_blockers` | same | Each external audience has one blocker in `REPORTED`, and none in `CONTAINED`. `INTERNAL` has none |
| `test_hold_transition_table[source, target]` | `tests/unit/test_hold_workflow.py` | The pairs of section 10 are legal. Each other pair raises `IllegalTransition` |
| `test_blocked_transition_saves_nothing` | `tests/services/test_incident_service.py` | After `TransitionBlocked`, the cause is empty in the database, and no `LAB` item exists |
| `test_transition_writes_audit` | same | One audit entry with the source and the target |
| `test_place_hold_sets_lot_held` | `tests/services/test_hold_service.py` | The lot status is `HELD` after `place` |
| `test_held_lot_cannot_enter_batch` | same | `record_batch` raises `HeldLotError`, and no batch exists |
| `test_release_frees_lot` | same | The lot status is `AVAILABLE` after `release` |
| `test_release_keeps_lot_held_for_second_hold` | same | With two holds on one lot, one release leaves `HELD` |
| `test_confirm_needs_note_or_file` | same | `confirm` without both raises `IllegalTransition` |
| `test_escalate_is_safe_to_run_twice` | same | Two runs give one `ESCALATED` hold and one audit entry |
| `test_send_external_in_reported_is_blocked` | `tests/services/test_notification_service.py` | `NotificationBlocked`, and no notification row |
| `test_send_stores_state_and_simulated_flag` | same | `state_at_send` equals the state, and the flag is set for `SUPPLIER` |
| `test_get_by_readonly_role_changes_no_hold` | `tests/views/test_incident.py` | After a GET on the list and on the hold page, the overdue hold keeps its state |
| `test_blocked_transition_shows_requirements` | same | The response is 200 and holds the message of each unmet requirement |
| `test_batch_form_offers_no_held_lot` | `tests/views/test_capture.py` | The batch page does not show the code of the held lot |
| `test_command_prints_count` | `tests/services/test_hold_service.py` | `call_command("escalate_overdue_holds")` prints `1` for one overdue hold |

## Proof

- [ ] Unit: `uv run pytest` passes, and coverage is 85% or more.
- [ ] Unit: `grep -rn -e maybe_escalate -e check_transition kitchentrace` prints nothing.
- [ ] Live: as `demo_incident_manager`, walk incident 1 from `REPORTED` to `DOCUMENTED`. Pass: each step first lists its unmet requirements, and then passes after you supply them.
- [ ] Live: in `REPORTED`, send a notification to the authority. Pass: the page shows the refusal message, and the list shows no new notification.
- [ ] Live: place a hold on the pork lot, and then open `/batches/new/` as `demo_kitchen_staff`. Pass: the lot is not in the list.
- [ ] Live: set the deadline of a hold to the past, open the hold page as `demo_authority_readonly`, and run the command. Pass: the state changes only after the command.
- [ ] Perf: skip, because no hot path changes.

## Do not

- Do not send a real message to any outside party.
- Do not add a hold state or an incident state.
- Do not change the incident pages beyond the items in the file table. PR-17 owns the design.
