# PR-08: one policy table, class-based views, forms, and services

Goal: one table decides each permission, each POST passes through a form, and each view calls a service.

| Item | Value |
| --- | --- |
| Branch | `pr-08-policy-views-forms` |
| Depends on | PR-07 |
| Defects closed | B3, B13, and the 403 on list pages for the incident manager |
| User review before merge | no |

## Read first

- Sections 4, 5, 6, and 8 of `contracts.md`.
- Each `views.py`, `forms.py`, and `urls.py` in `kitchentrace/`.
- `kitchentrace/accounts/permissions.py` and `kitchentrace/accounts/decorators.py`.
- `templates/base.html`, `templates/home.html`, and `templates/403.html`.

## Files

| Path | Action | Notes |
| --- | --- | --- |
| `kitchentrace/core/policy.py` | create | `Permission`, `Policy`, `POLICY` with the table of section 5 |
| `kitchentrace/core/errors.py` | create | Section 4 |
| `kitchentrace/core/views.py` | create | `PolicyRequiredMixin`, `HomeView`, `permission_denied`, `page_not_found` |
| `kitchentrace/core/services.py` | create | `TenantService` |
| `kitchentrace/core/context_processors.py` | edit | Add `permissions(request)`, which returns the `can` object |
| `kitchentrace/evidence/audit.py` | create | `AuditLog.record()`. PR-11 adds the hash chain |
| `kitchentrace/operations/services.py` | create | The four capture services, without the methods marked PR-10 and PR-12 |
| `kitchentrace/operations/queries.py` | create | `ExceptionQueue` |
| `kitchentrace/incidents/services.py` | create | `IncidentService.report()` only |
| `kitchentrace/operations/forms.py` | rewrite | See the form table |
| `kitchentrace/incidents/forms.py`, `kitchentrace/evidence/forms.py` | edit, create | See the form table |
| each `views.py` | rewrite | The view classes of section 6 |
| each `urls.py` | edit | `View.as_view()`, with the same path and name |
| each template | edit | `{% url %}`, `can.NAME`, and form rendering |
| `templates/403.html` | edit | Shows the menu and one sentence about the missing permission |
| `kitchentrace/accounts/permissions.py`, `decorators.py` | delete | `policy.py` and the mixin replace them |
| `kitchentrace/lineage/views.py`, `evaluate.py` | edit | Use `ExceptionQueue` |
| `tests/views/routes.py` | create | The route table for the generated tests |
| `pyproject.toml` | edit | Remove the `per-file-ignores` lines that name PR-08 |

## Forms

| Form | Fields | Rules |
| --- | --- | --- |
| `DeliveryForm` | `supplier`, `invoice_ref`, `lines_text` | `clean_lines_text` returns a list of `DeliveryLineInput`. A bad line is a form error with its line number |
| `BatchForm` | `dish`, `kitchen`, `notes`, `entered_late`, `lots`, `meal`, `new_meal_name` | `lots` is a multiple choice of lots, with the lots of today as the initial value. See the meal rule below |
| `SessionForm` | `location`, `date`, `slot`, `roster_ref`, `headcount`, `roster_count`, `notes`, `meals` | `meals` is a multiple choice of meals |
| `SampleForm` | `meal`, `batch`, `session`, `storage_slot` | No extra rule. The mixin scopes the three choices |
| `IncidentReportForm` | from PR-07 | No change |
| `HoldForm` | from PR-07 | No change |
| `HoldConfirmForm` | `evidence_note`, `evidence` | A note or a file is necessary |
| `TransitionForm` | `to_state`, `cause`, `corrective_list`, `lab_note`, `false_alarm_reason` | `to_state` is a choice of `IncidentState` |
| `NotificationForm` | `audience`, `subject`, `body`, `why`, `what_next`, `by_when`, `evidence_ref` | `audience` is a choice of `Audience` |
| `EvidenceForm` | `kind`, `source`, `note`, `file`, `incident`, `delivery`, `batch`, `sample`, `hold` | The mixin scopes the five choices |

Each form with a choice of tenant rows extends `TenantFormMixin`.
A view gives the organization to the form in `get_form_kwargs`.
Meal rule: today no screen creates a meal, so a batch of a user never reaches a session in a trace.
`meal` is a choice of the meals of today and of the next day, and `new_meal_name` is a text field.
The form refuses values in both fields.
`BatchService.record_batch` links the batch to the meal, and first creates the meal for a new name.
Both fields can stay empty, because a batch without a meal is a legal record with a gap.

The line format of `lines_text` stays `product, quantity, unit`, with `kg` as the default unit.
PR-16 replaces the text area with rows.

## Views

Each view class sets `permission`, and a view with a POST handler also sets `write_permission`.
A list page uses the view permission, and its create page uses the create permission.

```python
class DeliveryListView(PolicyRequiredMixin, ListView):
    permission = Permission.RECEIVING_VIEW
    template_name = "operations/receiving.html"
    context_object_name = "deliveries"
    paginate_by = 50

    def get_queryset(self):
        return (
            Delivery.objects.for_org(self.org).select_related("supplier").order_by("-received_at")
        )


class DeliveryCreateView(PolicyRequiredMixin, FormView):
    permission = Permission.RECEIVING_CREATE
    form_class = DeliveryForm
    template_name = "operations/receiving_form.html"
    success_url = reverse_lazy("receiving")

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "org": self.org}

    def form_valid(self, form):
        service = ReceivingService(org=self.org, actor=self.request.user)
        delivery = service.record_delivery(
            supplier=form.cleaned_data["supplier"],
            invoice_ref=form.cleaned_data["invoice_ref"],
            lines=form.cleaned_data["lines_text"],
        )
        if delivery.state == DeliveryState.DUPLICATE_FLAGGED:
            messages.warning(self.request, _("Cảnh báo trùng: đã có phiếu giao giống hệt hôm nay."))
        return super().form_valid(form)
```

The other views follow this pattern.
The incident transition view, the hold views, and the notification view keep their calls to `incidents/transitions.py`.
PR-10 moves those calls into services.

A service method runs inside `transaction.atomic()` and ends with `self.audit.record(...)`.
The action names of the audit entries stay as they are today, for example `delivery.create`.

## Templates

- Replace each of the 56 hardcoded paths with a `{% url %}` tag.
- Replace each role comparison with a `can` test, for example `{% if can.HOLD_MANAGE %}`.
- Render each field with its label and its errors. Keep the present `id` values, such as `f-to`.
- Render the choices of `to_state` and `audience` from the form, and not from fixed `<option>` tags.

## Steps

1. Write `policy.py` and its unit tests.
2. Write `tests/views/routes.py` and the two generated tests. Make sure that they fail.
3. Write `errors.py`, `services.py`, `AuditLog`, the mixin, and the context processor.
4. Write the services and their tests, one service at a time.
5. Rewrite the forms.
6. Rewrite the views and the URL files of one app at a time, in the order `operations`, `lineage`, `incidents`, `evidence`.
7. Change the templates of the same app, and run its tests.
8. Delete `permissions.py`, `decorators.py`, and each `_audit` helper.
9. Remove each blind `except` block in the views. Remove the ruff ignore lines that name PR-08.
10. Change `tests/views/test_smoke.py` to read `tests/views/routes.py`.
11. Run the proof commands.

## Tests

```python
# tests/views/routes.py
@dataclass(frozen=True)
class Route:
    name: str
    permission: Permission | None  # None means that a login is sufficient
    write_permission: Permission | None = None
    kwargs: tuple[str, ...] = ()  # names of the object fixtures, for example ("incident",)
    post_only: bool = False


ROUTES: list[Route] = [...]  # one row for each row of section 6 that exists after this PR
```

| Test | File | Asserts |
| --- | --- | --- |
| `test_policy_has_a_row_for_each_permission` | `tests/unit/test_policy.py` | A table without one member raises `ValueError` |
| `test_policy_refuses_write_for_readonly_role` | same | A table that gives `HOLD_MANAGE` to `AUTHORITY_READONLY` raises `ValueError` |
| `test_readonly_role_has_view_permissions_only` | same | Each permission of `AUTHORITY_READONLY` in `POLICY` ends with `.view` |
| `test_route_table_matches_resolver` | `tests/views/test_policy_matrix.py` | The names in `ROUTES` equal the names in the URL resolver, without `admin`, `login`, and `logout` |
| `test_each_view_uses_the_policy_mixin` | same | Each resolved view class extends `PolicyRequiredMixin` |
| `test_get[route, role]` | same | 200 for a role with the permission, and 403 for each other role |
| `test_post_refused[route, role]` | same | A POST returns 403 for a role without the write permission |
| `test_readonly_role_cannot_post[route]` | same | A POST by `AUTHORITY_READONLY` returns 403 on each route |
| `test_403_uses_the_page_template` | same | The 403 response holds the menu |
| `test_object_of_other_org_is_404[route]` | `tests/views/test_tenant_sweep.py` | A user of `other_org` gets 404 on each route with an object id |
| `test_form_choices_hold_own_rows_only[route]` | same | No create page shows the name of a row of `other_org` |
| `test_post_with_foreign_id_creates_nothing` | same | A POST with an id of `other_org` in a choice returns 200 with a form error |
| `test_bad_delivery_line_is_a_form_error` | `tests/views/test_forms.py` | The line `Thịt heo,abc,kg` returns 200, names line 1, and creates no delivery |
| `test_record_delivery_creates_lots_and_audit` | `tests/services/test_receiving_service.py` | Two lines give two lots, two lines, and one audit entry |
| `test_line_without_lot_code_gets_proxy_code` | same | The lot has a proxy code and no supplier code |
| `test_find_duplicate_needs_equal_lines` | same | Equal lines on one local date give a duplicate. A different quantity gives none |
| `test_record_delivery_rolls_back_on_error` | same | An error in line 2 leaves no delivery and no lot |
| `test_record_batch_links_lots` | `tests/services/test_batch_service.py` | Three lots give three `BatchLotUse` rows. A late batch gives `PROBABLE` |
| `test_record_batch_links_meal` | same | A batch with a meal gives one `MealBatch` row |
| `test_record_batch_creates_meal_for_new_name` | same | A new name gives one meal with the local date of today |
| `test_user_data_reaches_session_in_trace` | `tests/views/test_capture.py` | After a delivery, a batch with a new meal, and a session through the views, the forward trace of the lot holds the session |
| `test_record_session_sets_mismatch` | `tests/services/test_session_service.py` | 1062 of 1100 gives no mismatch, and 900 of 1100 gives a mismatch |
| `test_sample_without_links_is_uncertain` | `tests/services/test_sample_service.py` | A sample with no batch gets `UNCERTAIN` |
| `test_exception_queue_counts` | `tests/services/test_exception_queue.py` | On the seed data, each of the seven counts equals the count of the old query |

The parametrized tests build their cases from `ROUTES` and `POLICY`, so a new route needs one new row only.

## Proof

- [ ] Unit: `uv run pytest` passes, and coverage is 85% or more. Raise `fail_under` to 85.
- [ ] Unit: `grep -rn 'href="/' templates` prints nothing.
- [ ] Unit: `grep -rnE 'role (==|!=)' templates` prints nothing.
- [ ] Unit: `grep -rn "request.POST" kitchentrace` prints nothing.
- [ ] Live: log in as each of the seven demo users, and read the menu. Pass: the menu shows only the items that the policy table permits.
- [ ] Live: as `demo_incident_manager`, open `/receiving/`. Pass: the list shows, with no create button.
- [ ] Live: as `demo_authority_readonly`, open `/receiving/`. Pass: the styled 403 page shows.
- [ ] Live: as `demo_kitchen_staff`, record one delivery with two lines, one batch, and one sample. Pass: each record shows in its list.
- [ ] Perf: skip, because no hot path changes.

## Do not

- Do not change a URL path or a URL name.
- Do not change the trace engine. PR-09 owns it.
- Do not add the workflow classes or the hold rule. PR-10 owns them.
- Do not change the page design. PR-14, PR-16, and PR-17 own it.
