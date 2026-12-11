# PR-16: capture forms for a phone in a kitchen

Goal: no capture form asks for a database id or a text format, and each form works with one hand at 360 px.

| Item | Value |
| --- | --- |
| Branch | `pr-16-capture-ux` |
| Depends on | PR-14 |
| Defects closed | the three forms that ask for typed ids or typed lines |
| User review before merge | yes, for the new screens |

## Read first

- Requirements FR-001 to FR-006 in `docs/product/requirements.md`.
- `kitchentrace/operations/forms.py`, `views.py`, and `services.py`.
- `templates/operations/` and `templates/home.html`.
- `templates/components/` and `tests/e2e/conftest.py` from PR-14.

## Present state after PR-14

- The delivery form takes its lines as text, one line for each product.
- The batch form and the session form show plain multiple choice lists.
- The home page is the same for each role.
- Lists have pages, and no search.

## Files

| Path | Action | Notes |
| --- | --- | --- |
| `kitchentrace/operations/forms.py` | edit | `DeliveryLineForm`, `DeliveryLineFormSet`. Changes to the four capture forms |
| `kitchentrace/operations/views.py`, `urls.py` | edit | `DeliveryRowView`, `BatchLotOptionsView`, list search |
| `kitchentrace/operations/services.py` | edit | A rejected line creates no lot |
| `kitchentrace/core/views.py` | edit | `HomeView` picks one of two page variants |
| `templates/operations/receiving_form.html`, `_delivery_row.html` | edit, create | The row layout |
| `templates/operations/batch_form.html`, `_lot_options.html` | edit, create | The lot search list |
| `templates/operations/session_form.html`, `sample_form.html` | edit | Meal list, and choices that follow the meal |
| `templates/operations/receiving.html`, `batches.html`, `sessions.html`, `samples.html` | edit | A search field and the pagination partial |
| `templates/home.html`, `templates/home_capture.html`, `templates/home_oversight.html` | edit, create | The two variants |
| `static/css/pages.css` | edit | Row layout and sticky save bar |
| `tests/views/routes.py` | edit | Two rows |
| `tests/e2e/test_capture_pages.py` | create | See the test table |

## Delivery form

| Field of one row | Type | Rule |
| --- | --- | --- |
| `product_name` | text with a `datalist` of the known products | Necessary |
| `qty_received` | decimal, with `inputmode="decimal"` | Necessary, 0 or more |
| `unit` | choice: `kg`, `g`, `l`, `ml`, and three count units | Default `kg` |
| `qty_invoiced` | decimal | Optional. A different value opens a quantity conflict |
| `lot_code` | text | Optional. An empty value gives a proxy code |
| `rejected` | checkbox | With it, `reject_reason` is necessary |
| `reject_reason` | text | Shows only for a rejected row |
| `photo` | file, with `capture="environment"` | Optional, with the upload rules of PR-11 |

- The page starts with five rows. A row with no product name and no quantity counts as empty.
- The button for a new row sends `hx-get` to `receiving_row` with the next index.
- The response holds the new row and one out-of-band element that sets `TOTAL_FORMS`.
- Without JavaScript, the five rows still work.
- A delivery needs one row or more that is not empty.
- A rejected row gives a `DeliveryLine` with `rejected` and no lot.
- After a save, a suspected duplicate shows a warning with a link to its resolve page.
- `lines_text` and its parser go.

## Batch form

- The lot list shows the lots of the last three days, with the lots of today selected.
- A search field sends `hx-get` to `batch_lot_options` with `q`, and the server returns the list partial.
- The search matches the lot code, the product name, and the supplier name.
- A held lot shows as a disabled row with the label for `HELD`.
- The meal field offers the meals of today and of the next day, and a text field takes the name of a new meal.
- A late batch needs the checkbox `entered_late`. The form shows the consequence in one sentence.

## Session form and sample form

- The session form lists the meals of the selected date, each with its dishes.
- After a save with a headcount mismatch, the page shows a warning with a link to the correction page.
- The sample form first asks for the meal.
- A change of the meal sends `hx-get` to the same page with `?meal=<id>`.
- The server then returns the form with the batches and the sessions of that meal.
- If the meal has one batch and one session, the form selects them.

## Home page

| Variant | Shown to | Content |
| --- | --- | --- |
| capture | a role with one capture create permission or more | Four large actions, the counts of today, and the last five records of the user |
| oversight | each other role | Active incidents, overdue holds, exception counts, and the last audit entries |

A role with `can.INCIDENT_TRANSITION` gets the oversight variant, with links to the capture lists.
The view decides with `POLICY`, and not with role names.

## Lists

- Each of the four lists reads `q` and `date` from the query string.
- The search of deliveries matches the supplier and the invoice reference. The other lists match their main name field.
- The pagination links keep `q` and `date`.

## Steps

1. Record the server time of the delivery POST on `main` with the perf test below.
2. Write the form tests and the view tests. Make sure that they fail.
3. Write the row form, the formset, and the row view. Change the delivery view and template.
4. Add the rule for rejected rows to the service.
5. Write the lot options view and the batch template.
6. Change the session form and the sample form.
7. Write the two home variants.
8. Add search to the four lists.
9. Write the browser tests, and take screenshots of each changed page at 360 px for the user.
10. Run the proof commands.

## Tests

| Test | File | Asserts |
| --- | --- | --- |
| `test_empty_rows_are_ignored` | `tests/views/test_capture.py` | Five rows with two empty rows give three lines |
| `test_delivery_needs_one_row` | same | Five empty rows return 200 with a form error |
| `test_rejected_row_needs_reason` | same | A rejected row without a reason is a form error |
| `test_rejected_row_creates_no_lot` | `tests/services/test_receiving_service.py` | The line has `rejected` and no lot |
| `test_row_view_returns_row_and_total` | `tests/views/test_capture.py` | `GET receiving_row?index=5` holds the field name `lines-5-product_name` and `TOTAL_FORMS` with 6 |
| `test_invoiced_quantity_opens_conflict` | same | A row with 40 received and 45 invoiced gives a line in `open_conflicts()` |
| `test_lot_options_search` | same | `q` with a product name returns the lots of that product only |
| `test_lot_options_show_held_lot_disabled` | same | The row of a held lot has the `disabled` attribute |
| `test_lot_options_hold_own_org_only` | `tests/views/test_tenant_sweep.py` | No lot code of `other_org` shows |
| `test_batch_form_preselects_lots_of_today` | `tests/views/test_capture.py` | The lot of today is selected, and the lot of two days before is not |
| `test_sample_form_follows_meal` | same | With `?meal=<id>`, the batch choices are the batches of that meal |
| `test_home_variant_by_permission[role]` | `tests/views/test_home.py` | `KITCHEN_STAFF` gets the capture template, and `AUTHORITY_READONLY` gets the oversight template |
| `test_list_search_and_pages_keep_query` | `tests/views/test_capture.py` | `?q=` filters the delivery list, and the next page link holds `q` |
| `test_delivery_post_is_fast` | `tests/views/test_perf.py` | The median server time of five POST requests with five rows is under 500 ms |
| `test_capture_pages_pass_axe_at_360` | `tests/e2e/test_capture_pages.py` | No serious or critical axe violation on the four create pages |
| `test_controls_are_44_px` | same | Each button, input, and select on the four create pages is 44 px high or more |
| `test_add_row_in_browser` | same | A select of the new row button gives a sixth row, and the save stores six lines |

## Proof

- [ ] Unit: `uv run pytest` passes, and coverage is 85% or more.
- [ ] Unit: `uv run pytest -m e2e tests/e2e/test_capture_pages.py` passes.
- [ ] Unit: `grep -rn -e lines_text -e lot_ids -e meal_ids kitchentrace templates` prints nothing.
- [ ] Live: at 360 px, as `demo_storekeeper`, record a delivery with five rows, one without a lot code and one rejected. Pass: the time is under 3 minutes, and each row shows in the delivery.
- [ ] Live: record a batch with three lots and a new meal. Pass: the time is under 1 minute.
- [ ] Live: record a session with that meal, and open the forward trace of one of the three lots. Pass: the trace reaches the new session.
- [ ] Perf: the metric is the server time of the delivery POST. Compare with the number of step 1. Fail: more than 500 ms.
- [ ] Review: the user approves the screenshots before the merge.

## Do not

- Do not add a JavaScript library. htmx and plain HTML are sufficient.
- Do not change the incident pages. PR-17 owns them.
- Do not remove the path without JavaScript for the first five rows.
