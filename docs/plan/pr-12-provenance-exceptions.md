# PR-12: provenance changes and exception actions

Goal: a user can clear each exception from the exception page, and each provenance change leaves a record.

| Item | Value |
| --- | --- |
| Branch | `pr-12-provenance-exceptions` |
| Depends on | PR-11 |
| Defects closed | B10 in full |
| User review before merge | yes, for the new screens |

## Read first

- Sections 6, 7, and 8 of `contracts.md`, the rows and methods with the mark PR-12.
- `kitchentrace/lineage/provenance.py`. No production code calls it today.
- `kitchentrace/operations/queries.py` and `templates/operations/exceptions.html`.

## Present state

- The exception page lists seven categories and offers no action.
- `provenance.py` holds a table of legal changes and a table of necessary fields. Only tests call it.
- `GET /exceptions/` uses 33 queries.

## Files

| Path | Action | Notes |
| --- | --- | --- |
| `kitchentrace/lineage/provenance.py` | rewrite | `ProvenanceMachine`, with the two present tables as enum tables |
| `kitchentrace/operations/models.py` | edit | New model `ProvenanceChange` |
| `kitchentrace/operations/migrations/0003_*.py` | create | The new model |
| `kitchentrace/operations/services.py` | edit | The six methods with the mark PR-12 in section 8 |
| `kitchentrace/operations/forms.py` | edit | The six resolve forms of section 6 |
| `kitchentrace/operations/views.py`, `urls.py` | edit | The six resolve views. `ExceptionListView` with at most 12 queries |
| `kitchentrace/evidence/forms.py`, `views.py` | edit | `EvidenceForm` gets the field `supersedes` |
| `templates/operations/exceptions.html` | edit | One action link for each item |
| `templates/operations/exception_resolve.html` | create | One template for the six forms |
| `tests/views/routes.py` | edit | Six rows |

## Provenance machine

```python
# kitchentrace/lineage/provenance.py
class ProvenanceMachine:
    ALLOWED: Mapping[
        Provenance | None, frozenset[Provenance]
    ]  # the present table. None means a new record
    REQUIRED_FIELDS: Mapping[Provenance, tuple[str, ...]]  # the present table

    @classmethod
    def require(
        cls, source: Provenance | None, target: Provenance, fields: Mapping[str, object]
    ) -> None:
        """Raises ProvenanceError for an illegal change or for a missing field."""

    @classmethod
    def change(
        cls,
        obj,
        target: Provenance,
        *,
        fields: Mapping[str, object],
        actor,
        attr: str | None = "provenance",
    ) -> ProvenanceChange:
        """Calls `require`, sets `obj.<attr>` and saves the object, and creates the ProvenanceChange row.
        With `attr=None`, the provenance is a computed value, and the method only records the change."""


def confirmed_fields(
    actor, artifact: str
) -> dict: ...  # the present helper, with the same four keys
```

`ProvenanceChange.fields` stores the given fields as JSON, with each time as ISO text.

## The six actions

| Category | Service method | Effect | Provenance record |
| --- | --- | --- | --- |
| Lot without a supplier code | `ReceivingService.set_lot_code` | Sets `external_code`. The proxy code stays | `MISSING` to `CONFIRMED` on the lot, with `attr=None` |
| Sample without links | `SampleService.link_sample` | Sets the batch and the session | `UNCERTAIN` to `CONFIRMED` on the sample |
| Quantity conflict | `ReceivingService.settle_conflict` | Sets `qty_settled` and `settle_note`. Both old quantities stay | `CONFLICTING` to `CONFIRMED` on the line, with `attr=None` |
| Suspected duplicate | `ReceivingService.dismiss_duplicate` | State `DUPLICATE_DISMISSED`, with a note | `CONFLICTING` to `CONFIRMED` on the delivery, with `attr=None` |
| Suspected duplicate | `ReceivingService.merge_duplicate` | State `DUPLICATE_MERGED`. Each lot of the copy gets the status `DISCARDED` | `CONFLICTING` to `OUTDATED` on the delivery, with `attr=None` |
| Meal without a batch | `BatchService.link_meal` | Creates the `MealBatch` rows | none, because the link has no stored provenance |
| Headcount mismatch | `SessionService.correct_counts` | Sets both numbers, with a note. `save()` computes the flag again | none |

Rules:

- Each method runs in one transaction and writes one audit entry with the old values in `detail`.
- `merge_duplicate` raises `DomainError` for a copy with a lot that a batch uses.
- `set_lot_code` raises `DomainError` for a code that another lot of the same supplier and product has.
- A late batch has no action. The page says that a late entry is a fact of the record.
- A new evidence item with a value in `supersedes` changes the old item to `OUTDATED` through the machine.
- A view catches `DomainError`, and shows its message as a form error.

Each action has one page.

| URL name | View | Form | Service method |
| --- | --- | --- | --- |
| `exception_lot_code` | `LotCodeView` | `LotCodeForm` | `set_lot_code` |
| `exception_sample_link` | `SampleLinkView` | `SampleLinkForm` | `link_sample` |
| `exception_line_settle` | `LineSettleView` | `LineSettleForm` | `settle_conflict` |
| `exception_duplicate` | `DuplicateResolveView` | `DuplicateResolveForm` | `dismiss_duplicate`, `merge_duplicate` |
| `exception_meal_batches` | `MealBatchLinkView` | `MealBatchLinkForm` | `link_meal` |
| `exception_session_counts` | `SessionCountsView` | `SessionCountsForm` | `correct_counts` |

Each of the six views needs `exceptions.resolve`.
`DuplicateResolveForm` has the fields `action` and `note`.
`action` is a choice of `dismiss` and `merge`.

## Page

- Each item of the exception page gets one link to its resolve page.
- The resolve page shows the record, the reason that it is an exception, and the form.
- After a success, the view redirects to `/exceptions/` with a message.
- `ExceptionListView` reads each category with one query, with `select_related` for each name that the page shows.

## Steps

1. Rewrite `provenance.py` with the enum tables, and port its present tests.
2. Add `ProvenanceChange`, and create the migration.
3. Write one service test for each action. Make sure that the tests fail.
4. Write the six service methods.
5. Write the forms, the views, the URL rows, and the two templates.
6. Add `supersedes` to `EvidenceForm`.
7. Add the query limit test for the exception page, and remove the extra queries.
8. Take screenshots of the exception page and of one resolve page for the user.
9. Run the proof commands.

## Tests

| Test | File | Asserts |
| --- | --- | --- |
| `test_allowed_table[source, target]` | `tests/unit/test_provenance_machine.py` | Each pair of the table passes. Each other pair raises `ProvenanceError` |
| `test_required_fields[target]` | same | A change without one necessary field raises `ProvenanceError` with the field name |
| `test_outdated_is_final` | same | Each change from `OUTDATED` raises `ProvenanceError` |
| `test_change_writes_record` | `tests/services/test_provenance_change.py` | One `ProvenanceChange` row with the old state, the new state, and the actor |
| `test_set_lot_code_clears_exception` | `tests/services/test_exception_actions.py` | The lot leaves `lots_without_code()`, and the forward trace shows `CONFIRMED` for the lot |
| `test_set_lot_code_refuses_used_code` | same | `DomainError`, and the lot keeps no supplier code |
| `test_link_sample_clears_exception` | same | The sample leaves `unlinked_samples()` and has `CONFIRMED` |
| `test_settle_conflict_keeps_both_quantities` | same | The line leaves `open_conflicts()`, and both old quantities stay |
| `test_dismiss_duplicate` | same | The delivery leaves `flagged_duplicates()`, and its lots keep their status |
| `test_merge_duplicate_discards_lots` | same | The lots of the copy have `DISCARDED` |
| `test_merge_refuses_used_lot` | same | `DomainError` for a copy with a lot in a batch |
| `test_link_meal_clears_exception` | same | The meal leaves `meals_without_batch()` |
| `test_correct_counts_clears_mismatch` | same | The session leaves `headcount_mismatches()`, and the audit entry holds the old numbers |
| `test_superseded_evidence_is_outdated` | `tests/views/test_evidence.py` | The old item has `OUTDATED`, and the list shows both items |
| `test_illegal_change_is_a_form_error` | `tests/views/test_exceptions.py` | A second POST to link a linked sample returns 200 with a form error |
| `test_exception_page_uses_at_most_12_queries` | same | `django_assert_max_num_queries(12)` on the seed data |
| `test_each_item_has_an_action_link` | same | The page holds one resolve URL for one item of each of the six categories |

## Proof

- [ ] Unit: `uv run pytest` passes, and coverage is 85% or more.
- [ ] Unit: `grep -rn "ProvenanceMachine" kitchentrace --include=services.py` prints one line or more.
- [ ] Live: as `demo_storekeeper`, open `/exceptions/`, and clear one item of each of the six categories. Pass: each item leaves the list.
- [ ] Live: open `/audit/`. Pass: one entry shows for each action, with the old values.
- [ ] Live: open the forward trace of the lot that got a supplier code. Pass: the lot shows the label for `CONFIRMED`.
- [ ] Perf: the metric is SQL queries for `GET /exceptions/`. The baseline is 33. Fail: more than 12.
- [ ] Review: the user approves the two screenshots before the merge.

## Do not

- Do not delete a delivery, a lot, or a quantity. Each action keeps the old values.
- Do not change a provenance value outside `ProvenanceMachine.change`.
- Do not add an action for late batches.
