# PR-06: enums, the tenant base, and a custom user

Goal: a wrong state name fails at import time, and each tenant model gets its organization rule from one base class.

| Item | Value |
| --- | --- |
| Branch | `pr-06-enums-tenant-user` |
| Depends on | PR-05 |
| Defects closed | none. This PR prepares PR-07 and PR-08 |
| User review before merge | no |

## Read first

- Sections 2, 3, 7, and 13 of `contracts.md`.
- `kitchentrace/core/literals.py` and each `models.py`.
- `kitchentrace/operations/management/commands/seed_demo.py` and `seed_incident.py`.

## Scope

This PR changes types and names only.
PR-07 changes the shape of the data.

| Change | Detail |
| --- | --- |
| Enums | The eight `TextChoices` classes of section 2 replace the lists in `literals.py` |
| Tenant base | Each model with an `org` field extends `TenantModel`. `OrgQuerySet` and `OrgManager` go |
| Child querysets | `DeliveryLine`, `BatchLotUse`, `MealBatch`, and `SessionMeal` get a queryset with `for_org` |
| Form base | `TenantFormMixin` in `kitchentrace/core/forms.py` |
| User | `accounts.User` extends `AbstractUser`, and `AUTH_USER_MODEL = "accounts.User"` |
| Membership | `user` becomes a one-to-one key, and `org` uses `PROTECT` |
| Renames | `RetainedSample.verification_state` and `EvidenceItem.verification_status` both become `provenance` |
| Removals | The model `IncidentTask`, and the hold states `IN_PROGRESS`, `BLOCKED`, and `AWAITING_VERIFICATION` |
| Migrations | Delete each `0001_initial.py`, and create the migrations again |
| Tests | The folder layout of section 13, with `factory_boy` factories |

A database from an earlier commit does not work after this PR.
Delete `db.sqlite3`, and run the seed commands again.

## Files

| Path | Action | Notes |
| --- | --- | --- |
| `kitchentrace/core/enums.py` | create | Section 2 of `contracts.md`, with the two helper sets |
| `kitchentrace/core/models.py` | create | `TenantQuerySet`, `TenantModel` |
| `kitchentrace/core/forms.py` | create | `TenantFormMixin` |
| `kitchentrace/core/wording.py` | create | `BANNED_PHRASES`, moved from `literals.py` |
| `kitchentrace/core/context_processors.py` | create | `enums(request)` returns the enum classes for templates |
| `kitchentrace/core/literals.py` | delete | Replaced by `enums.py` and `wording.py` |
| `kitchentrace/accounts/models.py` | edit | `User`, `Organization`, `Membership` |
| `kitchentrace/accounts/admin.py` | edit | Register `User` with `UserAdmin` |
| each other `models.py` | edit | `TenantModel` base and enum choices |
| each `migrations/0001_initial.py` | replace | Output of `makemigrations` |
| each view, seed command, and `evaluate.py` | edit | Enum members in the place of bare strings, and `get_user_model()` |
| `kitchentrace/incidents/views.py`, `transitions.py`, `templates/incidents/list.html` | edit | Remove the task list and the task creation |
| `kitchentrace/core/templatetags/kitchen.py` | edit | The `prov` filter returns `Provenance(value).label` |
| templates with a state comparison | edit | `IncidentState.RESOLVED` in the place of `"RESOLVED"` |
| `tests/conftest.py`, `tests/factories.py` | rewrite | Section 13 of `contracts.md` |
| the present test files | move | See the table below |
| `pyproject.toml` | edit | Dev dependencies `factory-boy` and `time-machine` |

| Present file | New place |
| --- | --- |
| `tests/test_templates.py`, `test_smoke.py`, `test_roles.py` | `tests/views/` |
| `tests/test_capture.py`, `test_receiving.py`, `test_incident.py`, `test_evidence.py` | `tests/views/` |
| `tests/test_trace.py`, `test_tree.py`, `test_evaluation.py` | `tests/services/` |
| `tests/test_settings.py`, `test_repo_hygiene.py` | `tests/unit/` |

## Details

Django marks a `TextChoices` class as safe for templates, so a template can read `IncidentState.RESOLVED`.
Add `kitchentrace.core.context_processors.enums` to the template configuration.

```python
def enums(request):
    return {
        "Role": Role,
        "Provenance": Provenance,
        "IncidentState": IncidentState,
        "HoldState": HoldState,
        "Audience": Audience,
        "DeliveryState": DeliveryState,
        "LotStatus": LotStatus,
        "EvidenceKind": EvidenceKind,
    }
```

Each factory for a child object takes the organization from its parent.

```python
class LotFactory(DjangoModelFactory):
    class Meta:
        model = Lot

    org = factory.SubFactory(OrganizationFactory)
    supplier = factory.SubFactory(SupplierFactory, org=factory.SelfAttribute("..org"))
    product = factory.SubFactory(ProductFactory, org=factory.SelfAttribute("..org"))
    external_code = factory.Sequence(lambda n: f"EXT-{n:04d}")
```

Write one factory for each model, with these names.

```text
OrganizationFactory  UserFactory        MembershipFactory  SupplierFactory     ProductFactory
LotFactory           DeliveryFactory    DeliveryLineFactory  BatchFactory      BatchLotUseFactory
MealFactory          MealBatchFactory   LocationFactory    SessionFactory      SessionMealFactory
SampleFactory        IncidentFactory    HoldFactory        NotificationFactory EvidenceFactory
```

## Steps

1. Write `enums.py`, `models.py`, `forms.py`, `wording.py`, and `context_processors.py` in `kitchentrace/core/`.
2. Write the unit tests for the enums and the bare string scan. Make sure that the scan fails.
3. Add the `User` model, and set `AUTH_USER_MODEL` in the base configuration.
4. Change each model to `TenantModel` and to enum choices. Apply the two renames.
5. Delete `IncidentTask` and its three uses.
6. Replace each bare state string in Python code with its enum member.
7. Replace each state comparison in a template with the enum member.
8. Delete the four `0001_initial.py` files, and run `uv run python manage.py makemigrations accounts operations incidents evidence`.
9. Write `tests/factories.py` and the new `tests/conftest.py`, and move the test files.
10. Change the moved tests to the new fixtures only where an import or a model name changed.
11. Delete `kitchentrace/core/literals.py`.
12. Run the proof commands.

## Tests

| Test | File | Asserts |
| --- | --- | --- |
| `test_enum_values_are_stable` | `tests/unit/test_enums.py` | The value list of each enum equals the list that `literals.py` had, minus the three hold states |
| `test_enum_labels_are_vietnamese` | same | No label equals its value |
| `test_hold_open_and_incident_active_sets` | same | `HoldState.OPEN` and `IncidentState.ACTIVE` hold the members of section 2 |
| `test_no_bare_state_string_in_python` | same | An `ast` scan of `kitchentrace/**/*.py` finds no string constant that equals an enum value |
| `test_user_model_is_custom` | `tests/services/test_tenant.py` | `get_user_model()._meta.label` is `accounts.User` |
| `test_second_membership_raises` | same | A second membership for one user raises `IntegrityError` |
| `test_for_org_returns_own_rows` | same | `Lot.objects.for_org(org)` leaves out a lot of `other_org` |
| `test_child_queryset_for_org` | same | `DeliveryLine.objects.for_org(org)` leaves out a line of `other_org` |
| `test_each_model_has_a_tenant_rule` | same | Each model of the four apps extends `TenantModel` or has a queryset with `for_org` |
| `test_tenant_form_scopes_choices` | same | A form with `TenantFormMixin` offers suppliers of its organization only |
| `test_factories_keep_one_org` | same | `LotFactory()` and `BatchLotUseFactory()` give objects with one organization |
| `test_templates_can_read_enums` | `tests/views/test_templates.py` | A template with `{{ IncidentState.RESOLVED }}` renders `RESOLVED` |

The scan in `test_no_bare_state_string_in_python` skips `core/enums.py` and each `migrations` folder.
`test_each_model_has_a_tenant_rule` skips `Organization`, `User`, and `Membership`.

## Proof

- [ ] Unit: `uv run pytest` passes on SQLite, and the CI matrix passes on PostgreSQL.
- [ ] Unit: `grep -rn "literals" kitchentrace tests` prints nothing.
- [ ] Unit: `uv run python manage.py makemigrations --check --dry-run` prints `No changes detected`.
- [ ] Live: do the live test setup on a new database, and log in as `demo_kitchen_staff`. Pass: the home page renders with seed data.
- [ ] Live: log in as `demo_incident_manager`, and open `/incidents/1/`. Pass: the state chip shows a Vietnamese label.
- [ ] Perf: skip, because no hot path changes.

## Do not

- Do not change a relation, add a constraint, or rename other fields. PR-07 owns those changes.
- Do not write a data migration. The migrations start again from zero.
- Do not keep `OrgManager` as an alias.
