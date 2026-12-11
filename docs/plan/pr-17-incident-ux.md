# PR-17: incident workspace

Goal: a manager runs an incident from one page, and the keyboard alone is sufficient.

| Item | Value |
| --- | --- |
| Branch | `pr-17-incident-ux` |
| Depends on | PR-14 |
| Defects closed | none. This PR completes use cases UC4 to UC8 on the screen |
| User review before merge | yes, for the new screens |

## Read first

- Requirements FR-007 to FR-014 in `docs/product/requirements.md`.
- Sections 8, 9, and 10 of `contracts.md`.
- `kitchentrace/incidents/` in full, `kitchentrace/evidence/dossier.py`, and `static/js/explorer.js`.
- `templates/incidents/`, `templates/trace/`, and `templates/evidence/dossier.html`.

## Present state after PR-14

- The report form shows three long plain lists for lots, sessions, and meals.
- The workspace page shows the data, and the next step is on a second page.
- A manager places one hold at a time.
- The notification page has no preview.
- The explorer drawing needs a mouse.

## Files

| Path | Action | Notes |
| --- | --- | --- |
| `kitchentrace/incidents/forms.py` | edit | `HoldBulkForm`. Search widgets for `IncidentReportForm` |
| `kitchentrace/incidents/views.py`, `urls.py` | edit | `IncidentLotOptionsView`, `HoldBulkCreateView`. A richer context for the workspace |
| `kitchentrace/incidents/services.py` | edit | `HoldService.place_for_scope` |
| `kitchentrace/incidents/presenters.py` | create | `Stepper`, `NextStep`. See the block below |
| `templates/incidents/new.html`, `_lot_options.html` | edit, create | Search lists |
| `templates/incidents/detail.html` | rewrite | The workspace layout below |
| `templates/incidents/hold_bulk.html` | create | The list of holds to create, with one form |
| `templates/incidents/notify.html`, `holds.html`, `trace.html` | edit | Preview, gate reason, and the shared trace partial |
| `templates/trace/explorer.html`, `static/js/explorer.js` | edit | Keyboard use, and a table view of the same rows |
| `templates/evidence/dossier.html`, `static/css/pages.css` | edit | Report sections and print rules |
| `tests/views/routes.py` | edit | Two rows |
| `tests/e2e/test_incident_pages.py` | create | See the test table |

## Workspace page

The page has these blocks, in this order:

1. Title, case count, and the state chip.
2. A stepper with the five main states. The present state has `aria-current="step"`.
3. The next step card: each possible target, with its unmet requirements.
4. Exposure: the numbers of batches, meals, sessions, and people, and the number of unresolved links.
5. Holds: the numbers by state, the overdue holds, and the action for scope holds.
6. Notifications, evidence, and the timeline from the audit log.

```python
# kitchentrace/incidents/presenters.py
@dataclass(frozen=True)
class Step:
    state: IncidentState
    label: str
    status: Literal["done", "current", "todo"]


class Stepper:
    def __init__(self, incident: Incident): ...
    def steps(self) -> list[Step]: ...           # the five main states. FALSE_ALARM shows as a note


@dataclass(frozen=True)
class RequirementLink:
    requirement: Requirement
    url: str | None                              # the page where the user supplies the item
    label: str


class NextStep:
    def __init__(self, incident: Incident, policy_role: Role): ...
    def targets(self) -> list[tuple[TransitionStatus, list[RequirementLink]]]: ...
```

| Requirement code | Link target |
| --- | --- |
| `has_hold` | `hold_bulk_new` |
| `lab_evidence`, `has_evidence` | `evidence_new` with the incident in the query string |
| `has_notification` | `incident_notify` |
| each text requirement | `incident_transition`, with the focus on that field |

A target with no unmet requirement shows one button that sends the transition form.
A role without `incident.transition` sees the card as text, with no button.

## Other pages

Report form:

- The lot field has a search list, as the batch form of PR-16 has. The view is `IncidentLotOptionsView`.
- The session list shows the sessions of the last three days first, and a date field changes the day.
- The meal list follows the selected sessions.

Scope holds:

- `HoldService.place_for_scope` creates one hold for each suspect lot and one hold for each batch of the exposure.
- It leaves out a lot or a batch that already has a hold of the incident in `OPEN` or `CONFIRMED`.
- The page lists each hold before the user sends the form, with one assignee and one deadline for all.
- The assignee choice holds the users of the organization with `hold.confirm`.

Notification page:

- A change of the audience sends `hx-get` to the same page with `?audience=`, and fills the subject and the body from `preview`.
- A blocked audience shows as a disabled choice, with the gate reason as text beside it.
- The page keeps the note that an external send is simulated.

Explorer:

- Each node of the drawing is a focus stop with a text name. The Enter key selects it.
- The arrow keys move to the next node in the same column or the next column.
- The side panel is a live region, so a screen reader reads the selected node.
- A link below the drawing shows the same rows as a table.

Report:

- The sections are Summary, Scope, Trace, Unresolved, Evidence, Actions, Notifications, Timeline, and Resolution.
- A section without data says so in one sentence. It never disappears.
- Print rules hide the menu and the buttons, and keep each table row on one page.

## Steps

1. Record the query count of `GET /incidents/1/` on `main` with the perf test below.
2. Write the presenter tests and the service test for scope holds. Make sure that they fail.
3. Write `presenters.py` and `place_for_scope`.
4. Rewrite the workspace template.
5. Write the scope hold page and the lot options view.
6. Change the notification page, the report, and the explorer.
7. Write the browser tests, and take screenshots of each changed page at 360 px and at 1280 px for the user.
8. Run the proof commands.

## Tests

| Test | File | Asserts |
| --- | --- | --- |
| `test_stepper_marks_states` | `tests/unit/test_incident_presenters.py` | In `CONTAINED`, two steps are done, one is current, and two are open |
| `test_next_step_links_each_requirement` | `tests/services/test_incident_presenters.py` | In `UNDER_INVESTIGATION` with no hold, the card links to `hold_bulk_new` |
| `test_place_for_scope_creates_lot_and_batch_holds` | `tests/services/test_hold_service.py` | One hold for the suspect lot and one for each batch of the exposure |
| `test_place_for_scope_is_safe_to_run_twice` | same | The second run creates no hold |
| `test_bulk_page_lists_holds_before_post` | `tests/views/test_incident.py` | The GET response names the lot and each batch, and creates no hold |
| `test_assignee_choices_are_own_org_with_permission` | same | The list holds a `STOREKEEPER` of the organization, and no user of `other_org` |
| `test_notify_preview_follows_audience` | same | `?audience=SUPPLIER` in `CONTAINED` fills the supplier subject |
| `test_blocked_audience_shows_reason` | same | In `REPORTED`, the choice for the authority is disabled, and the page shows the reason |
| `test_workspace_hides_buttons_without_permission` | same | `SITE_MANAGER` sees the next step card and no transition button |
| `test_report_shows_each_section` | `tests/views/test_evidence.py` | The nine section titles show, also for an incident with no hold |
| `test_explorer_has_table_view` | `tests/views/test_trace_views.py` | The page holds one table row for each row of `HopTable` |
| `test_workspace_uses_at_most_15_queries` | `tests/views/test_perf.py` | `django_assert_max_num_queries(15)` on incident 1 of the seed data |
| `test_incident_flow_with_keyboard_only` | `tests/e2e/test_incident_pages.py` | The test reports an incident and reaches `CONTAINED` with Tab, Enter, Space, and arrow keys only |
| `test_incident_pages_pass_axe` | same | No serious or critical axe violation on six pages |
| `test_explorer_arrow_keys_move_focus` | same | After the Right key, the focus is on a node of the next column |

The six pages of the axe test are the report form, the workspace, the trace page, the hold page, the notification page, and the report.

## Proof

- [ ] Unit: `uv run pytest` passes, and coverage is 85% or more.
- [ ] Unit: `uv run pytest -m e2e tests/e2e/test_incident_pages.py` passes.
- [ ] Live: with the keyboard only, as `demo_incident_manager`, report an incident for the pork lot and walk it to `DOCUMENTED`. Pass: no step needs the mouse.
- [ ] Live: in `UNDER_INVESTIGATION`, use the scope hold action. Pass: one hold shows for the lot and for each batch, each with the assignee and the deadline.
- [ ] Live: open the report, and open the print preview of the browser. Pass: the preview shows no menu and no button.
- [ ] Perf: the metric is SQL queries for `GET /incidents/1/`. Compare with the number of step 1. Fail: more than 15.
- [ ] Review: the user approves the screenshots before the merge.

## Do not

- Do not add a state, a guard, or a permission.
- Do not send a real notification.
- Do not write an interpretation of a lab result in a template. A lab document is an attachment only.
- Do not use the banned phrases of `kitchentrace/core/wording.py` in a new text.
