# PR-07: relations and constraints in the data model

Goal: the database and the models refuse the records that caused defects B2, B5, and B6.

| Item | Value |
| --- | --- |
| Branch | `pr-07-domain-model` |
| Depends on | PR-06 |
| Defects closed | B2 in part, B5, B6 |
| User review before merge | no |

## Read first

- Sections 3 and 7 of `contracts.md`.
- `kitchentrace/incidents/views.py`, `kitchentrace/incidents/transitions.py`, and `kitchentrace/evidence/views.py`.
- `kitchentrace/lineage/engine.py` and `kitchentrace/lineage/tree.py`, for each use of `resolution` and `qty`.
- The two seed commands and `evaluate.py`.

## Model changes

| Model | Change |
| --- | --- |
| each tenant model | `save()` calls `assert_same_org(self)`. See the block below |
| `Lot` | `code` becomes a property. `has_supplier_code` replaces `is_missing()`. New constraint `lot_has_a_code` |
| `Lot`, `Delivery`, `DeliveryLine`, `BatchLotUse`, `RetainedSample`, `ServingSession` | Keys to a parent row use `PROTECT`, as section 7 shows |
| `Delivery` | `resolution` becomes `duplicate_note`. The state alone says that a delivery is a suspected duplicate |
| `DeliveryLine` | `qty` becomes `qty_received`. New `qty_invoiced` and `qty_settled`. `resolution` becomes `settle_note` |
| `DeliveryLine` | Property `has_open_conflict`, and queryset method `open_conflicts()` |
| `Meal`, `ServingSession` | `date` uses the default `timezone.localdate` |
| `RetainedSample` | Queryset method `unlinked()` |
| each model with `unique_together` | `UniqueConstraint` with a name |
| `Incident` | Relations `suspect_lots`, `common_sessions`, and `common_meals`. New `common_meals_note`. Remove `suspect_lot_id` |
| `HoldAction` | Remove `scope_type`. `scope_text` becomes `scope_note`. New `scope_meal`, `confirmed_by`, and `confirmed_at` |
| `HoldAction` | Constraints `hold_one_scope` and `hold_has_scope`. Properties `scope_kind` and `is_overdue`. Queryset methods `open()` and `overdue(now)` |

Create the migrations again from zero, as PR-06 did.

```python
# kitchentrace/core/models.py
class CrossOrgLink(ValueError):
    """A row points to a row of another organization. This is a code defect, not a user error."""


def assert_same_org(instance) -> None:
    """For each foreign key of `instance` to a tenant row: raise CrossOrgLink for a different organization.
    A child model compares the organizations of its two parents."""
```

Three relations of `Incident` have no model class of their own.
Add one `m2m_changed` receiver in `kitchentrace/incidents/models.py` for the three relations.
For the action `pre_add`, the receiver raises `CrossOrgLink` for a row of another organization.

## Files

| Path | Change |
| --- | --- |
| `kitchentrace/operations/views.py` | Each `timezone.now().date()` becomes `timezone.localdate()`. The exception queries use `open_conflicts()` and `unlinked()` |
| `kitchentrace/lineage/engine.py`, `tree.py`, `views.py` | `line.has_open_conflict` replaces the test of `resolution` |
| `kitchentrace/incidents/forms.py` | New file with `IncidentReportForm` and `HoldForm`. See the block below |
| `kitchentrace/incidents/views.py` | `incident_new` and `hold_new` use the two forms. The detail and trace views loop over `suspect_lots` and `common_sessions` |
| `kitchentrace/incidents/transitions.py` | The guard for common meals passes with one row in `common_meals` or with a note |
| `kitchentrace/evidence/views.py` | The report and the CSV read `suspect_lots` |
| `templates/incidents/new.html`, `hold_new.html` | Render the form fields and the form errors |
| `templates/incidents/detail.html`, `trace.html`, `holds.html`, `templates/evidence/dossier.html` | Show the new relations and `scope_kind` |
| the two seed commands, `evaluate.py` | Write the new fields. See the seed rules below |

```python
# kitchentrace/incidents/forms.py
class IncidentReportForm(TenantFormMixin, forms.ModelForm):
    class Meta:
        model = Incident
        fields = [
            "title",
            "case_count",
            "suspect_lots",
            "common_sessions",
            "common_meals",
            "common_meals_note",
            "sample_status",
        ]

    # case_count: IntegerField(min_value=1)


class HoldForm(TenantFormMixin, forms.ModelForm):
    class Meta:
        model = HoldAction
        fields = ["scope_lot", "scope_batch", "scope_meal", "scope_note", "assignee", "deadline"]

    # deadline: DateTimeField with a `datetime-local` widget, not required
    # clean(): at most one scope key, and a scope key or a note. The message names the rule.
    # save(): the state is ASSIGNED with an assignee, and PENDING without one
```

Seed rules:

- A lot without a supplier code gets a proxy code, so the new constraint passes.
- The seed line with the old value `UNRESOLVED` gets `qty_invoiced = qty_received + 5` and no `qty_settled`.
- The seed incident links the pork lot through `suspect_lots` and its sessions through `common_sessions`.
- The numbers of rows for each model stay equal to the numbers on `main`.

## Steps

1. Record the output of `uv run python manage.py evaluate` on `main` in a scratch file.
2. Write the tests of the table below. Make sure that they fail.
3. Change the models, and add `assert_same_org` and the receiver.
4. Delete the four `0001_initial.py` files, and run `makemigrations` again.
5. Write the two forms, and change the two views and the two templates.
6. Change the other call sites in the table.
7. Change the seed commands and `evaluate.py`.
8. Run `evaluate` again, and compare the output with the scratch file.
9. Run the proof commands.

## Tests

| Test | File | Asserts |
| --- | --- | --- |
| `test_lot_needs_a_code` | `tests/services/test_models.py` | A lot with no code raises `IntegrityError` |
| `test_hold_refuses_two_scopes` | same | A hold with a lot and a batch raises `IntegrityError` |
| `test_hold_needs_scope_or_note` | same | A hold with no scope key and an empty note raises `IntegrityError` |
| `test_line_conflict_is_open_until_settled` | same | `has_open_conflict` is `True` for different quantities, and `False` after `qty_settled` gets a value |
| `test_open_conflicts_queryset` | same | `open_conflicts()` returns the open line only |
| `test_cross_org_key_raises` | same | A lot with a supplier of `other_org` raises `CrossOrgLink` |
| `test_cross_org_child_raises` | same | A `BatchLotUse` with a batch and a lot of two organizations raises `CrossOrgLink` |
| `test_cross_org_relation_raises` | same | `incident.suspect_lots.add(lot of other_org)` raises `CrossOrgLink` |
| `test_meal_date_default_is_local_date` | same | At 23:30 UTC, a new meal gets the date of the next day in Vietnam |
| `test_duplicate_flag_at_0610_local` | `tests/views/test_receiving.py` | Two equal deliveries at 23:10 UTC give one delivery in `DUPLICATE_FLAGGED` |
| `test_incident_form_refuses_foreign_lot` | `tests/views/test_incident.py` | A POST with a lot id of `other_org` returns 200 with a form error and creates no incident |
| `test_incident_form_refuses_text_case_count` | same | A POST with `case_count=abc` returns 200 with a form error |
| `test_hold_form_refuses_bad_deadline` | same | A POST with `deadline=tomorrow` returns 200 with a form error |
| `test_report_csv_of_other_org_is_404` | `tests/views/test_evidence.py` | A user of `other_org` gets 404 on the report CSV of an incident |

The two time tests use `time_machine.travel`.

## Proof

- [ ] Unit: `uv run pytest` passes on SQLite, and the CI matrix passes on PostgreSQL.
- [ ] Unit: `uv run python manage.py makemigrations --check --dry-run` prints `No changes detected`.
- [ ] Live: compare the `evaluate` output of the branch with the scratch file of step 1. Pass: each metric value is equal.
- [ ] Live: log in as `demo_incident_manager`, open `/incidents/new/`, type `abc` in the case count field, and send the form. Pass: the page shows a field error and no error page.
- [ ] Live: open `/incidents/1/` and `/incidents/1/trace/`. Pass: the pork lot `LOT-HP-0610-A` shows as the suspect lot.
- [ ] Perf: skip, because no hot path changes.

## Do not

- Do not add the service classes in this PR. PR-08 owns them.
- Do not change the file fields. PR-11 owns them.
- Do not change the hold escalation or the lot status rule. PR-10 owns them.
