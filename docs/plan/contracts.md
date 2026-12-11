# Shared contracts

This file defines the target names, paths, and signatures.
Each PR spec refers to a section of this file.
A PR builds only the parts that its spec names.

## 1. Package layout

The layout is complete after PR-14.
PR-05 creates the `kitchentrace` package, and later PRs add the other files.

```text
manage.py
pyproject.toml
uv.lock
AGENTS.md
kitchentrace/
  __init__.py
  urls.py
  wsgi.py
  asgi.py
  settings/
    __init__.py
    base.py
    dev.py
    prod.py
    test.py
  core/
    apps.py
    enums.py
    wording.py
    errors.py
    models.py
    policy.py
    services.py
    forms.py
    views.py
    middleware.py
    context_processors.py
    templatetags/kitchen.py
    management/commands/export_diagrams.py
  accounts/
    apps.py  models.py  middleware.py  signals.py  services.py  forms.py  views.py  urls.py  admin.py
    management/commands/create_org_admin.py
    migrations/
  operations/
    apps.py  models.py  services.py  queries.py  forms.py  views.py  urls.py
    management/commands/seed_demo.py
    management/commands/seed_incident.py
    management/commands/evaluate.py
    migrations/
  lineage/
    apps.py  graph.py  rules.py  builder.py  service.py  presenters.py  layout.py
    provenance.py  views.py  urls.py
  incidents/
    apps.py  models.py  workflow.py  guards.py  services.py  notifiers.py  presenters.py
    forms.py  views.py  urls.py
    management/commands/escalate_overdue_holds.py
    migrations/
  evidence/
    apps.py  models.py  audit.py  storage.py  dossier.py  forms.py  views.py  urls.py
    management/commands/verify_audit_chain.py
    migrations/
templates/
  base.html
  components/
  accounts/  operations/  trace/  incidents/  evidence/
static/
  css/tokens.css  css/base.css  css/components.css  css/pages.css
  js/htmx.min.js  js/explorer.js  js/forms.js
locale/
  en/LC_MESSAGES/django.po
tests/
  conftest.py
  factories.py
  unit/
  services/
  views/
    routes.py
  e2e/
  golden/
tools/
docs/
```

Each app has an `AppConfig` with a full name and a short label.

| Package | `AppConfig.name` | `AppConfig.label` |
| --- | --- | --- |
| core | `kitchentrace.core` | `core` |
| accounts | `kitchentrace.accounts` | `accounts` |
| operations | `kitchentrace.operations` | `operations` |
| lineage | `kitchentrace.lineage` | `lineage` |
| incidents | `kitchentrace.incidents` | `incidents` |
| evidence | `kitchentrace.evidence` | `evidence` |

## 2. Enums

File: `kitchentrace/core/enums.py`. Built in PR-06.
Each enum is a `models.TextChoices` class, and each label uses `gettext_lazy`.

```python
class Role(models.TextChoices):
    KITCHEN_STAFF = "KITCHEN_STAFF", _("Nhân viên bếp")
    STOREKEEPER = "STOREKEEPER", _("Thủ kho")
    SITE_MANAGER = "SITE_MANAGER", _("Quản lý điểm phục vụ")
    FOOD_SERVICE_MANAGER = "FOOD_SERVICE_MANAGER", _("Quản lý suất ăn")
    INCIDENT_MANAGER = "INCIDENT_MANAGER", _("Quản lý sự cố")
    AUTHORITY_READONLY = "AUTHORITY_READONLY", _("Cơ quan (chỉ xem)")
    ORG_ADMIN = "ORG_ADMIN", _("Quản trị tổ chức")


class Provenance(models.TextChoices):
    CONFIRMED = "CONFIRMED", _("Đã xác minh")
    PROBABLE = "PROBABLE", _("Có thể")
    UNCERTAIN = "UNCERTAIN", _("Chưa chắc")
    MISSING = "MISSING", _("Thiếu")
    CONFLICTING = "CONFLICTING", _("Mâu thuẫn")
    OUTDATED = "OUTDATED", _("Cũ")


class IncidentState(models.TextChoices):
    REPORTED = "REPORTED", _("Đã báo")
    UNDER_INVESTIGATION = "UNDER_INVESTIGATION", _("Điều tra")
    CONTAINED = "CONTAINED", _("Khoanh vùng")
    RESOLVED = "RESOLVED", _("Giải quyết")
    DOCUMENTED = "DOCUMENTED", _("Hồ sơ")
    FALSE_ALARM = "FALSE_ALARM", _("Báo động giả")


class HoldState(models.TextChoices):
    PENDING = "PENDING", _("Chờ giao")
    ASSIGNED = "ASSIGNED", _("Đã giao")
    CONFIRMED = "CONFIRMED", _("Đã xác nhận")
    ESCALATED = "ESCALATED", _("Leo thang")
    RESOLVED = "RESOLVED", _("Đã gỡ")


class Audience(models.TextChoices):
    INTERNAL = "INTERNAL", _("Nội bộ")
    SITE = "SITE", _("Điểm phục vụ")
    SUPPLIER = "SUPPLIER", _("Nhà cung cấp")
    AUTHORITY = "AUTHORITY", _("Cơ quan")
    GROUP_REPS = "GROUP_REPS", _("Đại diện nhóm ăn")


class EvidenceKind(models.TextChoices):
    DELIVERY = "DELIVERY", _("Phiếu giao")
    PHOTO = "PHOTO", _("Ảnh")
    LAB = "LAB", _("Tài liệu lab")
    AUTHORITY = "AUTHORITY", _("Văn bản cơ quan")
    NOTE = "NOTE", _("Ghi chú")
    VERIFICATION = "VERIFICATION", _("Xác minh")


class LotStatus(models.TextChoices):
    AVAILABLE = "AVAILABLE", _("Sẵn dùng")
    HELD = "HELD", _("Đang giữ")
    USED = "USED", _("Đã dùng")
    DISCARDED = "DISCARDED", _("Đã hủy")


class DeliveryState(models.TextChoices):
    RECEIVED = "RECEIVED", _("Đã nhận")
    DUPLICATE_FLAGGED = "DUPLICATE_FLAGGED", _("Nghi trùng")
    DUPLICATE_DISMISSED = "DUPLICATE_DISMISSED", _("Không trùng")
    DUPLICATE_MERGED = "DUPLICATE_MERGED", _("Đã gộp")
```

Two groups of states get helper sets on their enum class.

```python
# HoldState
OPEN = {PENDING, ASSIGNED, ESCALATED}

# IncidentState
ACTIVE = {REPORTED, UNDER_INVESTIGATION, CONTAINED}


# Provenance
@classmethod
def weakest(cls, *values: "Provenance") -> "Provenance":
    """Order from strong to weak: CONFIRMED, PROBABLE, UNCERTAIN, MISSING, CONFLICTING."""
```

The old list had three more hold states: `IN_PROGRESS`, `BLOCKED`, and `AWAITING_VERIFICATION`.
No code sets them, so PR-06 removes them.

## 3. Tenant base

File: `kitchentrace/core/models.py`. Built in PR-06.

```python
class TenantQuerySet(models.QuerySet):
    def for_org(self, org):
        return self.filter(org=org)


class TenantModel(models.Model):
    org = models.ForeignKey("accounts.Organization", on_delete=models.PROTECT, related_name="+")

    objects = TenantQuerySet.as_manager()

    class Meta:
        abstract = True
```

A model with an `org` field extends `TenantModel`.
A child model without an `org` field gets its own queryset with a `for_org` method that joins through the parent.
The child models are `DeliveryLine`, `BatchLotUse`, `MealBatch`, and `SessionMeal`.

```python
class DeliveryLineQuerySet(models.QuerySet):
    def for_org(self, org):
        return self.filter(delivery__org=org)
```

PR-07 adds a guard for links between two organizations to the same file.

```python
class CrossOrgLink(ValueError):
    """A row points to a row of another organization. This is a code defect, not a user error."""


def assert_same_org(instance) -> None:
    """Raises CrossOrgLink for a foreign key to a tenant row of a different organization."""
```

`TenantModel.save()` and the `save()` of each child model call `assert_same_org(self)`.

A form with a choice of tenant rows extends `TenantFormMixin`, in `kitchentrace/core/forms.py`.

```python
class TenantFormMixin:
    def __init__(self, *args, org, **kwargs):
        super().__init__(*args, **kwargs)
        self.org = org
        # For each ModelChoiceField and ModelMultipleChoiceField:
        #   field.queryset = field.queryset.model.objects.for_org(org)
        # A field for a user model gets the users whose membership is in `org`.
```

## 4. Errors

File: `kitchentrace/core/errors.py`. Built in PR-08.

```python
class DomainError(Exception):
    """A rule of the domain refused the action. The message is safe to show to a user."""


class HeldLotError(DomainError): ...


class IllegalTransition(DomainError): ...


class TransitionBlocked(DomainError):
    def __init__(self, unmet: list["Requirement"]): ...


class ProvenanceError(DomainError): ...


class NotificationBlocked(DomainError):
    def __init__(self, unmet: list["Requirement"]): ...


class UploadRejected(DomainError): ...
```

A view catches `DomainError` only, and adds its message to the form as a non-field error.

## 5. Permissions and policy

File: `kitchentrace/core/policy.py`. Built in PR-08.

```python
class Permission(StrEnum):
    RECEIVING_VIEW = "receiving.view"
    RECEIVING_CREATE = "receiving.create"
    BATCH_VIEW = "batch.view"
    BATCH_CREATE = "batch.create"
    SESSION_VIEW = "session.view"
    SESSION_CREATE = "session.create"
    SAMPLE_VIEW = "sample.view"
    SAMPLE_CREATE = "sample.create"
    TRACE_VIEW = "trace.view"
    EXCEPTION_VIEW = "exceptions.view"
    EXCEPTION_RESOLVE = "exceptions.resolve"
    INCIDENT_VIEW = "incident.view"
    INCIDENT_CREATE = "incident.create"
    INCIDENT_TRANSITION = "incident.transition"
    HOLD_MANAGE = "hold.manage"
    HOLD_CONFIRM = "hold.confirm"
    NOTIFY_SEND = "notify.send"
    EVIDENCE_VIEW = "evidence.view"
    EVIDENCE_CREATE = "evidence.create"
    REPORT_VIEW = "report.view"
    AUDIT_VIEW = "audit.view"
    USER_MANAGE = "user.manage"

    @property
    def is_write(self) -> bool:
        """True for each permission whose name does not end in `.view`."""


class Policy:
    def __init__(self, table: Mapping[Permission, frozenset[Role]]): ...
    def allows(self, role: Role | str | None, permission: Permission) -> bool: ...
    def roles_for(self, permission: Permission) -> frozenset[Role]: ...
    def permissions_for(self, role: Role) -> frozenset[Permission]: ...


POLICY = Policy({...})  # the table below
```

`Policy.__init__` raises `ValueError` in two cases.
The first case is a `Permission` member without a row.
The second case is a write permission for `AUTHORITY_READONLY`.

The columns are `KITCHEN_STAFF` (KS), `STOREKEEPER` (SK), `SITE_MANAGER` (SM), `FOOD_SERVICE_MANAGER` (FM), `INCIDENT_MANAGER` (IM), `AUTHORITY_READONLY` (AR), and `ORG_ADMIN` (OA).

| Permission | KS | SK | SM | FM | IM | AR | OA |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `receiving.view` | x | x | x | x | x |  | x |
| `receiving.create` | x | x | x | x |  |  | x |
| `batch.view` | x | x | x | x | x |  | x |
| `batch.create` | x | x |  | x |  |  | x |
| `session.view` | x | x | x | x | x |  | x |
| `session.create` | x | x | x | x |  |  | x |
| `sample.view` | x | x | x | x | x |  | x |
| `sample.create` | x | x |  | x |  |  | x |
| `trace.view` | x | x | x | x | x | x | x |
| `exceptions.view` |  | x | x | x | x |  | x |
| `exceptions.resolve` |  | x | x | x | x |  | x |
| `incident.view` | x | x | x | x | x | x | x |
| `incident.create` | x | x | x | x | x |  | x |
| `incident.transition` |  |  |  | x | x |  | x |
| `hold.manage` |  |  |  | x | x |  | x |
| `hold.confirm` | x | x | x | x | x |  | x |
| `notify.send` |  |  |  | x | x |  | x |
| `evidence.view` | x | x | x | x | x | x | x |
| `evidence.create` | x | x | x | x | x |  | x |
| `report.view` |  |  | x | x | x | x | x |
| `audit.view` |  |  | x | x | x | x | x |
| `user.manage` |  |  |  |  |  |  | x |

The create rows equal the present `MATRIX` in `accounts/permissions.py`.
The view rows for receiving, batch, session, and sample are new.
They let `SITE_MANAGER` and `INCIDENT_MANAGER` read the capture lists.

View mixins live in `kitchentrace/core/views.py`.

```python
class PolicyRequiredMixin(LoginRequiredMixin):
    permission: Permission                      # needed for each method
    write_permission: Permission | None = None  # if set, needed for unsafe methods in place of `permission`

    def dispatch(self, request, *args, **kwargs):
        # 1. anonymous user          -> redirect to the login page
        # 2. no membership           -> PermissionDenied
        # 3. unsafe method and role AUTHORITY_READONLY -> PermissionDenied
        # 4. POLICY refuses the role -> PermissionDenied
        # 5. set self.org and self.role, then call super()
```

`PermissionDenied` renders `templates/403.html` through `handler403`.
A tenant object that belongs to another organization gives 404, through `get_object_or_404(Model.objects.for_org(self.org), pk=...)`.

Templates read permissions from the `can` object of a context processor.

```django
{% if can.EXCEPTION_VIEW %}<a href="{% url 'exceptions' %}">Ngoại lệ</a>{% endif %}
```

`can.<NAME>` is `True` for a permission that `POLICY` gives to the role of the request.
A second context processor, `enums`, gives each enum class to the templates under its class name.
`kitchentrace/core/wording.py` holds `BANNED_PHRASES`, the phrases that no page can show.

## 6. URL names

Paths that exist today keep their path and their name.

| Name | Path | View class | Permission | Form | Added in |
| --- | --- | --- | --- | --- | --- |
| `home` | `/` | `HomeView` | login only |  | exists |
| `login` | `/accounts/login/` | `LoginView` | none | `AuthenticationForm` | exists |
| `logout` | `/accounts/logout/` | Django `LogoutView`, POST only | login only |  | exists |
| `receiving` | `/receiving/` | `DeliveryListView` | `receiving.view` |  | exists |
| `receiving_new` | `/receiving/new/` | `DeliveryCreateView` | `receiving.create` | `DeliveryForm` | exists |
| `batches` | `/batches/` | `BatchListView` | `batch.view` |  | exists |
| `batch_new` | `/batches/new/` | `BatchCreateView` | `batch.create` | `BatchForm` | exists |
| `sessions` | `/sessions/` | `SessionListView` | `session.view` |  | exists |
| `session_new` | `/sessions/new/` | `SessionCreateView` | `session.create` | `SessionForm` | exists |
| `samples` | `/samples/` | `SampleListView` | `sample.view` |  | exists |
| `sample_new` | `/samples/new/` | `SampleCreateView` | `sample.create` | `SampleForm` | exists |
| `exceptions` | `/exceptions/` | `ExceptionListView` | `exceptions.view` |  | exists |
| `trace_explorer` | `/trace/` | `ExplorerView` | `trace.view` |  | exists |
| `trace_forward` | `/trace/forward/<int:lot_id>/` | `ForwardTraceView` | `trace.view` |  | exists |
| `trace_backward_session` | `/trace/backward/session/<int:session_id>/` | `BackwardSessionTraceView` | `trace.view` |  | exists |
| `trace_backward_meal` | `/trace/backward/meal/<int:meal_id>/` | `BackwardMealTraceView` | `trace.view` |  | exists |
| `incident_list` | `/incidents/` | `IncidentListView` | `incident.view` |  | exists |
| `incident_new` | `/incidents/new/` | `IncidentCreateView` | `incident.create` | `IncidentReportForm` | exists |
| `incident_detail` | `/incidents/<int:pk>/` | `IncidentDetailView` | `incident.view` |  | exists |
| `incident_transition` | `/incidents/<int:pk>/transition/` | `IncidentTransitionView` | `incident.transition` | `TransitionForm` | exists |
| `incident_trace` | `/incidents/<int:pk>/trace/` | `IncidentTraceView` | `incident.view` |  | exists |
| `incident_holds` | `/incidents/<int:pk>/holds/` | `HoldListView` | `incident.view` |  | exists |
| `hold_new` | `/incidents/<int:pk>/holds/new/` | `HoldCreateView` | `hold.manage` | `HoldForm` | exists |
| `hold_confirm` | `/incidents/<int:pk>/holds/<int:hid>/confirm/` | `HoldConfirmView`, POST only | `hold.confirm` | `HoldConfirmForm` | exists |
| `hold_release` | `/incidents/<int:pk>/holds/<int:hid>/release/` | `HoldReleaseView`, POST only | `hold.manage` | `HoldReleaseForm` | PR-10 |
| `incident_notify` | `/incidents/<int:pk>/notify/` | `NotifyView` | `notify.send` | `NotificationForm` | exists |
| `evidence_list` | `/evidence/` | `EvidenceListView` | `evidence.view` |  | exists |
| `evidence_new` | `/evidence/new/` | `EvidenceCreateView` | `evidence.create` | `EvidenceForm` | exists |
| `incident_report` | `/incidents/<int:pk>/report/` | `DossierView` | `report.view` |  | exists |
| `audit_list` | `/audit/` | `AuditListView` | `audit.view` |  | exists |
| `evidence_file` | `/evidence/<int:pk>/file/` | `EvidenceFileView` | `evidence.view` |  | PR-11 |
| `hold_file` | `/incidents/<int:pk>/holds/<int:hid>/file/` | `HoldFileView` | `incident.view` |  | PR-11 |
| `delivery_line_photo` | `/receiving/lines/<int:pk>/photo/` | `DeliveryLinePhotoView` | `receiving.view` |  | PR-11 |
| `exception_lot_code` | `/exceptions/lots/<int:pk>/code/` | `LotCodeView` | `exceptions.resolve` | `LotCodeForm` | PR-12 |
| `exception_sample_link` | `/exceptions/samples/<int:pk>/link/` | `SampleLinkView` | `exceptions.resolve` | `SampleLinkForm` | PR-12 |
| `exception_line_settle` | `/exceptions/lines/<int:pk>/settle/` | `LineSettleView` | `exceptions.resolve` | `LineSettleForm` | PR-12 |
| `exception_duplicate` | `/exceptions/deliveries/<int:pk>/duplicate/` | `DuplicateResolveView` | `exceptions.resolve` | `DuplicateResolveForm` | PR-12 |
| `exception_meal_batches` | `/exceptions/meals/<int:pk>/batches/` | `MealBatchLinkView` | `exceptions.resolve` | `MealBatchLinkForm` | PR-12 |
| `exception_session_counts` | `/exceptions/sessions/<int:pk>/counts/` | `SessionCountsView` | `exceptions.resolve` | `SessionCountsForm` | PR-12 |
| `password_change` | `/accounts/password/` | `PasswordChangeView` | login only | `PasswordChangeForm` | PR-13 |
| `otp_setup` | `/accounts/otp/setup/` | `OtpSetupView` | login only | `OtpSetupForm` | PR-13 |
| `otp_verify` | `/accounts/otp/verify/` | `OtpVerifyView` | login only | `OtpTokenForm` | PR-13 |
| `user_list` | `/accounts/users/` | `UserListView` | `user.manage` |  | PR-13 |
| `user_new` | `/accounts/users/new/` | `UserCreateView` | `user.manage` | `UserCreateForm` | PR-13 |
| `user_edit` | `/accounts/users/<int:pk>/` | `UserUpdateView` | `user.manage` | `UserUpdateForm` | PR-13 |
| `user_reset_password` | `/accounts/users/<int:pk>/reset-password/` | `UserPasswordResetView`, POST only | `user.manage` |  | PR-13 |
| `set_language` | `/i18n/setlang/` | Django `set_language` | none |  | PR-14 |
| `healthz` | `/healthz` | `HealthCheckMiddleware` | none |  | PR-15 |
| `receiving_row` | `/receiving/new/row/` | `DeliveryRowView` | `receiving.create` |  | PR-16 |
| `batch_lot_options` | `/batches/new/lots/` | `BatchLotOptionsView` | `batch.create` |  | PR-16 |
| `incident_lot_options` | `/incidents/new/lots/` | `IncidentLotOptionsView` | `incident.create` |  | PR-17 |
| `hold_bulk_new` | `/incidents/<int:pk>/holds/bulk/` | `HoldBulkCreateView` | `hold.manage` | `HoldBulkForm` | PR-17 |

## 7. Models

PR-06 and PR-07 build this shape, except for the fields with a PR note.
Each class extends `TenantModel` unless the comment says "child".

```python
# kitchentrace/accounts/models.py
class User(AbstractUser):
    must_change_password = models.BooleanField(default=False)  # PR-13


class Organization(models.Model):
    name = models.CharField(max_length=200, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Membership(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="membership"
    )
    org = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="memberships")
    role = models.CharField(max_length=32, choices=Role.choices)
```

```python
# kitchentrace/operations/models.py
class Supplier(TenantModel):
    canonical_name = models.CharField(max_length=200)
    external_ids = models.JSONField(default=list, blank=True)
    # UniqueConstraint(org, canonical_name)


class SupplierAlias(TenantModel):
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, related_name="aliases")
    alias = models.CharField(max_length=200)
    # UniqueConstraint(org, alias)


class Product(TenantModel):
    name = models.CharField(max_length=200)
    unit_options = models.JSONField(default=list, blank=True)
    # UniqueConstraint(org, name)


class Lot(TenantModel):
    supplier = models.ForeignKey(
        Supplier, null=True, blank=True, on_delete=models.SET_NULL, related_name="lots"
    )
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="lots")
    external_code = models.CharField(max_length=200, null=True, blank=True)
    proxy_code = models.CharField(max_length=200, null=True, blank=True)
    status = models.CharField(max_length=20, choices=LotStatus.choices, default=LotStatus.AVAILABLE)
    created_at = models.DateTimeField(auto_now_add=True)
    # CheckConstraint "lot_has_a_code": external_code or proxy_code is not null
    # property code -> external_code or proxy_code
    # property has_supplier_code -> bool(external_code)


class Delivery(TenantModel):
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="deliveries")
    received_at = models.DateTimeField(default=timezone.now)
    receiver = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    invoice_ref = models.CharField(max_length=200, blank=True)
    state = models.CharField(
        max_length=24, choices=DeliveryState.choices, default=DeliveryState.RECEIVED
    )
    duplicate_of = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL)
    duplicate_note = models.TextField(blank=True)  # was `resolution`


class DeliveryLine(models.Model):  # child of Delivery
    delivery = models.ForeignKey(Delivery, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    qty_received = models.DecimalField(max_digits=10, decimal_places=2)  # was `qty`
    qty_invoiced = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    qty_settled = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    settle_note = models.CharField(max_length=300, blank=True)  # was `resolution`
    unit = models.CharField(max_length=20, default="kg")
    lot = models.ForeignKey(
        Lot, null=True, blank=True, on_delete=models.SET_NULL, related_name="delivery_lines"
    )
    rejected = models.BooleanField(default=False)
    reject_reason = models.CharField(max_length=300, blank=True)
    photo = models.FileField(
        upload_to=evidence_path, storage=private_storage, null=True, blank=True
    )  # PR-11. Before PR-11: ImageField(upload_to="delivery/")
    # CheckConstraint: qty_received >= 0
    # property has_open_conflict -> qty_invoiced is set, differs from qty_received, and qty_settled is None
    # queryset: for_org(org), open_conflicts()


class PreparationBatch(TenantModel):
    dish = models.CharField(max_length=200)
    kitchen = models.CharField(max_length=200, default="Bếp trung tâm")
    started_at = models.DateTimeField(default=timezone.now)
    cook = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    notes = models.TextField(blank=True)
    entered_late = models.BooleanField(default=False)
    lots = models.ManyToManyField(Lot, through="BatchLotUse", related_name="batches")


class BatchLotUse(models.Model):  # child of PreparationBatch
    batch = models.ForeignKey(PreparationBatch, on_delete=models.CASCADE, related_name="lot_uses")
    lot = models.ForeignKey(Lot, on_delete=models.PROTECT, related_name="batch_uses")
    qty_used = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    provenance = models.CharField(
        max_length=20, choices=Provenance.choices, default=Provenance.CONFIRMED
    )
    basis = models.CharField(max_length=300, blank=True)
    # UniqueConstraint(batch, lot)


class Meal(TenantModel):
    name = models.CharField(max_length=200)
    date = models.DateField(default=timezone.localdate)
    batches = models.ManyToManyField(PreparationBatch, through="MealBatch", related_name="meals")


class MealBatch(models.Model):  # child of Meal
    meal = models.ForeignKey(Meal, on_delete=models.CASCADE, related_name="meal_batches")
    batch = models.ForeignKey(
        PreparationBatch, on_delete=models.CASCADE, related_name="meal_batches"
    )
    # UniqueConstraint(meal, batch)


class ServingLocation(TenantModel):
    name = models.CharField(max_length=200)


class ServingSession(TenantModel):
    location = models.ForeignKey(ServingLocation, on_delete=models.PROTECT, related_name="sessions")
    date = models.DateField(default=timezone.localdate)
    slot = models.CharField(max_length=50, default="trưa")
    roster_ref = models.CharField(max_length=200, blank=True)
    headcount = models.PositiveIntegerField(default=0)
    roster_count = models.PositiveIntegerField(default=0)
    headcount_mismatch = models.BooleanField(default=False)  # set in save(), rule unchanged
    notes = models.TextField(blank=True)
    meals = models.ManyToManyField(Meal, through="SessionMeal", related_name="sessions")


class SessionMeal(models.Model):  # child of ServingSession
    session = models.ForeignKey(
        ServingSession, on_delete=models.CASCADE, related_name="session_meals"
    )
    meal = models.ForeignKey(Meal, on_delete=models.CASCADE, related_name="session_meals")
    # UniqueConstraint(session, meal)


class RetainedSample(TenantModel):
    meal = models.ForeignKey(Meal, on_delete=models.PROTECT, related_name="samples")
    batch = models.ForeignKey(
        PreparationBatch, null=True, blank=True, on_delete=models.SET_NULL, related_name="samples"
    )
    session = models.ForeignKey(
        ServingSession, null=True, blank=True, on_delete=models.SET_NULL, related_name="samples"
    )
    taken_at = models.DateTimeField(default=timezone.now)
    keeper = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    storage_slot = models.CharField(max_length=100, blank=True)
    provenance = models.CharField(
        max_length=20, choices=Provenance.choices, default=Provenance.CONFIRMED
    )  # was `verification_state`
    # property is_unlinked -> batch is None or session is None
    # queryset: unlinked()


class ProvenanceChange(TenantModel):  # PR-12
    content_type = models.ForeignKey(ContentType, on_delete=models.PROTECT)
    object_id = models.PositiveBigIntegerField()
    target = GenericForeignKey("content_type", "object_id")
    from_state = models.CharField(max_length=20, choices=Provenance.choices)
    to_state = models.CharField(max_length=20, choices=Provenance.choices)
    fields = models.JSONField(default=dict)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
```

```python
# kitchentrace/incidents/models.py
class Incident(TenantModel):
    title = models.CharField(max_length=300)
    state = models.CharField(
        max_length=24, choices=IncidentState.choices, default=IncidentState.REPORTED
    )
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    reported_at = models.DateTimeField(default=timezone.now)
    case_count = models.PositiveIntegerField(default=1)
    suspect_lots = models.ManyToManyField(
        "operations.Lot", blank=True, related_name="incidents"
    )  # was `suspect_lot_id`
    common_sessions = models.ManyToManyField(
        "operations.ServingSession", blank=True, related_name="incidents"
    )  # was text
    common_meals = models.ManyToManyField(
        "operations.Meal", blank=True, related_name="incidents"
    )  # was text
    common_meals_note = models.TextField(blank=True)
    sample_status = models.TextField(blank=True)
    cause = models.TextField(blank=True)
    corrective_list = models.TextField(blank=True)
    false_alarm_reason = models.TextField(blank=True)


class HoldAction(TenantModel):
    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name="holds")
    scope_lot = models.ForeignKey(
        "operations.Lot", null=True, blank=True, on_delete=models.PROTECT, related_name="holds"
    )
    scope_batch = models.ForeignKey(
        "operations.PreparationBatch",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="holds",
    )
    scope_meal = models.ForeignKey(
        "operations.Meal", null=True, blank=True, on_delete=models.PROTECT, related_name="holds"
    )
    scope_note = models.CharField(max_length=300, blank=True)  # was `scope_text`
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_holds",
    )
    deadline = models.DateTimeField(null=True, blank=True)
    state = models.CharField(max_length=24, choices=HoldState.choices, default=HoldState.PENDING)
    evidence_file = models.FileField(
        upload_to=evidence_path, storage=private_storage, null=True, blank=True
    )  # PR-11. Before PR-11: evidence = ImageField(upload_to="holds/")
    evidence_note = models.TextField(blank=True)
    confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    confirmed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    # CheckConstraint "hold_one_scope": at most one of scope_lot, scope_batch, scope_meal is set
    # CheckConstraint "hold_has_scope": one scope key is set, or scope_note is not empty
    # property scope_kind -> "LOT" | "BATCH" | "MEAL" | "NOTE"
    # property is_overdue -> deadline is set, now > deadline, and state in HoldState.OPEN
    # queryset: open(), overdue(now)


class Notification(TenantModel):
    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name="notifications")
    audience = models.CharField(max_length=20, choices=Audience.choices)
    subject = models.CharField(max_length=300)
    body = models.TextField()
    why = models.TextField(blank=True)
    what_next = models.TextField(blank=True)
    by_when = models.CharField(max_length=200, blank=True)
    evidence_ref = models.CharField(max_length=300, blank=True)
    state_at_send = models.CharField(max_length=24, choices=IncidentState.choices)
    sent_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    sent_at = models.DateTimeField(default=timezone.now)
    simulated_external = models.BooleanField(default=False)
```

PR-06 deletes the model `IncidentTask`.
No page can show its rows, because the code never sets an assignee.

```python
# kitchentrace/evidence/models.py
class EvidenceItem(TenantModel):
    source = models.CharField(max_length=200, default="")
    uploader = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    timestamp = models.DateTimeField(default=timezone.now)
    kind = models.CharField(max_length=20, choices=EvidenceKind.choices)
    delivery = models.ForeignKey(
        "operations.Delivery", null=True, blank=True, on_delete=models.SET_NULL
    )
    batch = models.ForeignKey(
        "operations.PreparationBatch", null=True, blank=True, on_delete=models.SET_NULL
    )
    sample = models.ForeignKey(
        "operations.RetainedSample", null=True, blank=True, on_delete=models.SET_NULL
    )
    incident = models.ForeignKey(
        "incidents.Incident",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="evidence_items",
    )
    hold = models.ForeignKey(
        "incidents.HoldAction", null=True, blank=True, on_delete=models.SET_NULL
    )
    file = models.FileField(
        upload_to=evidence_path, storage=private_storage, null=True, blank=True
    )  # PR-11. Before PR-11: FileField(upload_to="evidence/")
    file_name = models.CharField(max_length=255, blank=True)  # PR-11, the name that the user gave
    file_sha256 = models.CharField(max_length=64, blank=True)  # PR-11
    note = models.TextField(blank=True)
    provenance = models.CharField(
        max_length=20, choices=Provenance.choices, default=Provenance.UNCERTAIN
    )  # was `verification_status`
    supersedes = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="superseded_by"
    )


class AuditEntry(TenantModel):
    seq = models.PositiveBigIntegerField()  # PR-11, counts from 1 inside one organization
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )  # PROTECT from PR-11
    action = models.CharField(max_length=300)
    timestamp = models.DateTimeField(default=timezone.now)
    object_type = models.CharField(max_length=100)
    object_id = models.CharField(max_length=100)
    detail = models.TextField(blank=True)
    incident = models.ForeignKey(
        "incidents.Incident",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_entries",
    )  # PROTECT from PR-11
    prev_hash = models.CharField(max_length=64, blank=True)  # PR-11
    entry_hash = models.CharField(max_length=64, blank=True)  # PR-11
    # Meta.ordering = ["timestamp", "id"]
    # UniqueConstraint(org, seq)                                 # PR-11
```

## 8. Services

Built in PR-08, unless a comment names a later PR.
Each service extends `TenantService`.

```python
# kitchentrace/core/services.py
class TenantService:
    def __init__(self, *, org: Organization, actor: User):
        self.org = org
        self.actor = actor
        self.audit = AuditLog(org=org, actor=actor)
```

```python
# kitchentrace/evidence/audit.py
class AuditLog:
    def __init__(self, *, org, actor): ...
    def record(
        self, action: str, obj: models.Model | None = None, *, detail: str = "", incident=None
    ) -> AuditEntry:
        """The only code that creates an AuditEntry. `object_type` is the model name in lower case."""
```

```python
# kitchentrace/operations/services.py
@dataclass(frozen=True)
class DeliveryLineInput:
    product_name: str
    qty_received: Decimal
    unit: str = "kg"
    qty_invoiced: Decimal | None = None
    lot_code: str = ""  # supplier lot code. Empty means: create a proxy code
    rejected: bool = False
    reject_reason: str = ""
    photo: UploadedFile | None = None


class ReceivingService(TenantService):
    def record_delivery(
        self,
        *,
        supplier: Supplier,
        invoice_ref: str,
        lines: Sequence[DeliveryLineInput],
        received_at: datetime | None = None,
    ) -> Delivery: ...
    def find_duplicate(
        self, *, supplier: Supplier, received_on: date, lines: Sequence[DeliveryLineInput]
    ) -> Delivery | None: ...
    def settle_conflict(
        self, line: DeliveryLine, *, qty_settled: Decimal, note: str
    ) -> DeliveryLine: ...  # PR-12
    def dismiss_duplicate(self, delivery: Delivery, *, note: str) -> Delivery: ...  # PR-12
    def merge_duplicate(self, delivery: Delivery, *, note: str) -> Delivery: ...  # PR-12
    def set_lot_code(self, lot: Lot, *, external_code: str) -> Lot: ...  # PR-12


class BatchService(TenantService):
    def record_batch(
        self,
        *,
        dish: str,
        kitchen: str,
        lots: Sequence[Lot],
        notes: str = "",
        entered_late: bool = False,
        started_at: datetime | None = None,
        meal: Meal | None = None,
        new_meal_name: str = "",
    ) -> PreparationBatch:
        """Links the batch to `meal`, or to a new meal with `new_meal_name` and the local date of today.
        Raises HeldLotError for a lot with the status HELD (PR-10)."""

    def link_meal(self, meal: Meal, *, batches: Sequence[PreparationBatch]) -> Meal: ...  # PR-12


class SessionService(TenantService):
    def record_session(
        self,
        *,
        location: ServingLocation,
        date: date,
        slot: str,
        roster_ref: str,
        headcount: int,
        roster_count: int,
        meals: Sequence[Meal],
        notes: str = "",
    ) -> ServingSession: ...
    def correct_counts(
        self, session: ServingSession, *, headcount: int, roster_count: int, note: str
    ) -> ServingSession: ...  # PR-12


class SampleService(TenantService):
    def record_sample(
        self,
        *,
        meal: Meal,
        batch: PreparationBatch | None = None,
        session: ServingSession | None = None,
        storage_slot: str = "",
    ) -> RetainedSample: ...
    def link_sample(
        self, sample: RetainedSample, *, batch: PreparationBatch, session: ServingSession
    ) -> RetainedSample: ...  # PR-12
```

The duplicate rule for `find_duplicate` has three parts.
The earlier delivery has the same organization and the same supplier.
Its local receive date equals `received_on`.
Its lines equal the new lines as a multiset of product name in lower case, `qty_received`, and unit.

```python
# kitchentrace/operations/queries.py
class ExceptionQueue:
    """The one home of the seven exception queries."""

    def __init__(self, org): ...
    def lots_without_code(self) -> QuerySet[Lot]: ...
    def unlinked_samples(self) -> QuerySet[RetainedSample]: ...
    def open_conflicts(self) -> QuerySet[DeliveryLine]: ...
    def flagged_duplicates(self) -> QuerySet[Delivery]: ...
    def headcount_mismatches(self) -> QuerySet[ServingSession]: ...
    def late_batches(self) -> QuerySet[PreparationBatch]: ...
    def meals_without_batch(self) -> QuerySet[Meal]: ...
    def counts(self) -> dict[str, int]: ...  # keys: the seven method names
```

```python
# kitchentrace/incidents/services.py
class IncidentService(TenantService):
    def report(
        self,
        *,
        title: str,
        case_count: int,
        suspect_lots: Sequence[Lot] = (),
        common_sessions: Sequence[ServingSession] = (),
        common_meals: Sequence[Meal] = (),
        common_meals_note: str = "",
        sample_status: str = "",
    ) -> Incident: ...
    def transition(
        self,
        incident: Incident,
        target: IncidentState,
        *,
        cause: str | None = None,
        corrective_list: str | None = None,
        false_alarm_reason: str | None = None,
        lab_note: str | None = None,
    ) -> Incident: ...  # PR-10


class HoldService(TenantService):  # PR-10
    def place(
        self,
        incident: Incident,
        *,
        scope_lot: Lot | None = None,
        scope_batch: PreparationBatch | None = None,
        scope_meal: Meal | None = None,
        scope_note: str = "",
        assignee: User | None = None,
        deadline: datetime | None = None,
    ) -> HoldAction: ...
    def place_for_scope(
        self,
        incident: Incident,
        result: "TraceResult",
        *,
        assignee: User | None,
        deadline: datetime | None,
    ) -> list[HoldAction]: ...  # PR-17
    def confirm(
        self, hold: HoldAction, *, note: str = "", file: UploadedFile | None = None
    ) -> HoldAction: ...
    def release(self, hold: HoldAction, *, note: str) -> HoldAction: ...
    @staticmethod
    def escalate_overdue(now: datetime | None = None) -> int: ...


class NotificationService(TenantService):  # PR-10
    def preview(self, incident: Incident, audience: Audience) -> tuple[str, str]: ...
    def send(
        self,
        incident: Incident,
        *,
        audience: Audience,
        subject: str = "",
        body: str = "",
        why: str = "",
        what_next: str = "",
        by_when: str = "",
        evidence_ref: str = "",
    ) -> Notification: ...
```

## 9. Lineage

Built in PR-09. Edges point from supply to consumption.

```text
supplier -> delivery -> lot -> batch -> meal -> session -> group
```

A forward trace follows the edges from a lot.
A backward trace follows the edges in reverse from a session or a meal.

```python
# kitchentrace/lineage/graph.py
class NodeKind(StrEnum):
    SUPPLIER = "supplier"
    DELIVERY = "delivery"
    LOT = "lot"
    BATCH = "batch"
    MEAL = "meal"
    SESSION = "session"
    GROUP = "group"
    GAP = "gap"


@dataclass(frozen=True)
class NodeKey:
    kind: NodeKind
    id: str  # the primary key as text. A gap uses "<kind of its parent>-<parent id>"

    def __str__(self) -> str: ...  # "lot:12"


@dataclass(frozen=True)
class Node:
    key: NodeKey
    label: str
    sub: str = ""
    provenance: Provenance = Provenance.CONFIRMED
    basis: str = ""
    details: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Edge:
    source: NodeKey
    target: NodeKey
    provenance: Provenance
    basis: str = ""


class LineageGraph:
    def __init__(self, nodes: Iterable[Node], edges: Iterable[Edge]): ...
    def node(self, key: NodeKey) -> Node: ...
    def nodes_of(self, kind: NodeKind) -> list[Node]: ...
    def children(self, key: NodeKey) -> list[Edge]: ...
    def parents(self, key: NodeKey) -> list[Edge]: ...
    def gaps(self) -> list[Node]: ...
```

```python
# kitchentrace/lineage/builder.py
@dataclass(frozen=True)
class LineageRows:
    """Plain rows from the database. The assemble step uses no query."""

    lots: tuple[LotRow, ...]
    lot_uses: tuple[LotUseRow, ...]
    batches: tuple[BatchRow, ...]
    meal_batches: tuple[MealBatchRow, ...]
    meals: tuple[MealRow, ...]
    session_meals: tuple[SessionMealRow, ...]
    sessions: tuple[SessionRow, ...]
    delivery_lines: tuple[DeliveryLineRow, ...]


def assemble_forward(rows: LineageRows, roots: Sequence[int]) -> LineageGraph: ...
def assemble_backward(
    rows: LineageRows, *, sessions: Sequence[int] = (), meals: Sequence[int] = ()
) -> LineageGraph: ...


class LineageGraphBuilder:
    def __init__(self, org): ...
    def forward(self, lots: Sequence[Lot]) -> LineageGraph: ...  # at most 6 queries
    def backward(
        self, *, sessions: Sequence[ServingSession] = (), meals: Sequence[Meal] = ()
    ) -> LineageGraph: ...  # at most 6 queries
```

```python
# kitchentrace/lineage/service.py
@dataclass(frozen=True)
class Exposure:
    batch_ids: tuple[int, ...]
    meal_ids: tuple[int, ...]
    session_ids: tuple[int, ...]
    headcount: int  # the sum of `headcount` over the sessions


@dataclass(frozen=True)
class TraceResult:
    graph: LineageGraph
    roots: tuple[NodeKey, ...]
    direction: Literal["forward", "backward"]

    @property
    def exposure(self) -> Exposure: ...


class TraceService:
    def __init__(self, org): ...
    def forward(self, lots: Sequence[Lot]) -> TraceResult: ...
    def backward(
        self, *, sessions: Sequence[ServingSession] = (), meals: Sequence[Meal] = ()
    ) -> TraceResult: ...
```

```python
# kitchentrace/lineage/presenters.py
@dataclass(frozen=True)
class HopRow:
    kind: NodeKind
    id: str
    label: str
    provenance: Provenance
    basis: str
    depth: int


class HopTable:
    def __init__(self, result: TraceResult): ...
    def rows(
        self,
    ) -> list[HopRow]: ...  # depth-first from each root. One row for each root and for each edge
    def unresolved(self) -> list[HopRow]: ...  # the rows with MISSING, UNCERTAIN, or CONFLICTING
    def write_csv(self, stream) -> None: ...  # header: hop_type,id,label,provenance,basis
```

```python
# kitchentrace/lineage/layout.py
class TreeLayout:
    def __init__(self, result: TraceResult): ...
    def compute(
        self,
    ) -> (
        dict
    ): ...  # keys: nodes, edges, width, height, root. One column for each NodeKind in trace order
```

A row for a root shows the provenance of its node.
Each other row shows the provenance of the edge that the walk followed.
`TreeLayout` draws each node one time, and gives it the weakest provenance of its edges in walk direction.

`kitchentrace/lineage/rules.py` holds `ProvenanceRules`, the one place that sets provenance in a trace.
Each method is a pure function of plain rows.

| Method | Result |
| --- | --- |
| `lot_node(lot)` | `MISSING` with the basis "proxy (no supplier lot)" for a lot without `external_code`. In other cases `CONFIRMED` with the basis "supplier lot" |
| `lot_to_batch(use, lot)` | `use.provenance`, with the basis `use.basis` |
| `batch_to_meal(batch)` | `PROBABLE` for a batch with `entered_late`. In other cases `CONFIRMED` |
| `meal_to_session(session)` | `UNCERTAIN` for a session with `headcount_mismatch`. In other cases `CONFIRMED` |
| `session_to_group(session)` | `MISSING` for a session without `roster_ref`. In other cases the result of `meal_to_session` |
| `lot_backward(use, lot, batch)` | `use.provenance` unless it is `CONFIRMED`. Then the result of `lot_node`. Then `PROBABLE` replaces `CONFIRMED` for a late batch |
| `lot_to_delivery(line, delivery)` | `CONFLICTING` for a line with an open conflict or a delivery in `DUPLICATE_FLAGGED`. In other cases `CONFIRMED` |
| `supplier_node()` | `CONFIRMED` with the basis "delivery source" |

These rules equal the present rules in `trace/engine.py`.
The forward graph uses the forward rules, and the backward graph uses `lot_backward` for the edge between a lot and a batch.

Each missing link gives one gap node with the provenance `MISSING`.

| Direction | Missing link | Label of the gap node |
| --- | --- | --- |
| backward | a session without a meal | `no meals bound` |
| backward | a meal without a batch | `meal <name> has no batches` |
| backward | a batch without a lot | `batch <dish> has no lots` |
| backward | a lot without a delivery line | `lot <code> has no delivery` |
| forward | a batch without a meal | `batch <dish> is in no meal` |
| forward | a meal without a session | `meal <name> has no session` |

The first four rows exist in the present engine. The last two rows are new.

## 10. Workflows

Built in PR-10.

```python
# kitchentrace/incidents/workflow.py
@dataclass(frozen=True)
class Requirement:
    code: str  # for example "cause"
    message: str  # Vietnamese text for the page


class Guard(Protocol):
    def unmet(self, incident: Incident) -> list[Requirement]: ...


@dataclass(frozen=True)
class Transition:
    source: IncidentState
    target: IncidentState
    guards: tuple[Guard, ...]


@dataclass(frozen=True)
class TransitionStatus:
    target: IncidentState
    unmet: tuple[Requirement, ...]

    @property
    def ready(self) -> bool: ...


class IncidentWorkflow:
    TRANSITIONS: tuple[Transition, ...]
    EXTERNAL_AUDIENCES = frozenset(
        {Audience.SITE, Audience.SUPPLIER, Audience.AUTHORITY, Audience.GROUP_REPS}
    )

    def __init__(self, incident: Incident): ...
    def available(self) -> list[TransitionStatus]: ...
    def unmet(self, target: IncidentState) -> list[Requirement]: ...  # raises IllegalTransition
    def apply(
        self, target: IncidentState
    ) -> None: ...  # raises IllegalTransition or TransitionBlocked. Sets the state. Does not save
    def notify_blockers(self, audience: Audience) -> list[Requirement]: ...
```

| Source | Target | Guards |
| --- | --- | --- |
| `REPORTED` | `UNDER_INVESTIGATION` | `CaseCountKnown`, `CommonMealsKnown`, `SampleStatusRecorded` |
| `REPORTED` | `FALSE_ALARM` | `FalseAlarmReasonGiven` |
| `UNDER_INVESTIGATION` | `CONTAINED` | `HasHold` |
| `UNDER_INVESTIGATION` | `FALSE_ALARM` | `FalseAlarmReasonGiven` |
| `CONTAINED` | `RESOLVED` | `CauseRecorded`, `CorrectiveActionsRecorded`, `LabEvidenceAttached` |
| `RESOLVED` | `DOCUMENTED` | `CauseRecorded`, `CorrectiveActionsRecorded`, `HasEvidence`, `HasNotification` |

| Guard | Requirement code | Unmet in this case |
| --- | --- | --- |
| `CaseCountKnown` | `case_count` | `case_count` is 0 |
| `CommonMealsKnown` | `common_meals` | No row in `common_meals`, and `common_meals_note` is empty |
| `SampleStatusRecorded` | `sample_status` | `sample_status` is empty |
| `FalseAlarmReasonGiven` | `false_alarm_reason` | `false_alarm_reason` is empty |
| `HasHold` | `has_hold` | The incident has no hold |
| `CauseRecorded` | `cause` | `cause` is empty |
| `CorrectiveActionsRecorded` | `corrective_list` | `corrective_list` is empty |
| `LabEvidenceAttached` | `lab_evidence` | No evidence item of the kind `LAB` links to the incident |
| `HasEvidence` | `has_evidence` | No evidence item links to the incident |
| `HasNotification` | `has_notification` | The incident has no notification |

`notify_blockers` returns one requirement for an external audience while the incident is in `REPORTED`.

```python
class HoldWorkflow:
    def __init__(self, hold: HoldAction): ...
    def can(self, target: HoldState) -> bool: ...
    def apply(
        self, target: HoldState
    ) -> None: ...  # raises IllegalTransition. Sets the state. Does not save
```

| Source | Target | Rule |
| --- | --- | --- |
| `PENDING` | `ASSIGNED` | The hold has an assignee |
| `PENDING`, `ASSIGNED`, `ESCALATED` | `CONFIRMED` | The caller gives a note or a file |
| `PENDING`, `ASSIGNED` | `ESCALATED` | The hold is overdue |
| `PENDING`, `ASSIGNED`, `ESCALATED`, `CONFIRMED` | `RESOLVED` | The caller gives a release note |

`HoldService` owns the effect on the lot.

- `place` with `scope_lot` sets the lot status to `HELD`.
- `release` sets the lot status to `AVAILABLE`, unless another open or `CONFIRMED` hold has the same lot.
- `BatchService.record_batch` raises `HeldLotError` for a lot with the status `HELD`.

```python
# kitchentrace/incidents/notifiers.py
class Notifier(Protocol):
    def deliver(self, notification: Notification) -> None: ...


class SimulatedNotifier:
    """Records the send only. Sets `simulated_external` for an external audience."""
```

## 11. Evidence files and audit chain

Built in PR-11.

```python
# kitchentrace/evidence/storage.py
def private_storage():
    return storages[
        "private"
    ]  # STORAGES["private"]: FileSystemStorage at KT_PRIVATE_MEDIA_ROOT, in memory for tests


ALLOWED_UPLOADS = {
    ".jpg": b"\xff\xd8\xff",
    ".jpeg": b"\xff\xd8\xff",
    ".png": b"\x89PNG\r\n\x1a\n",
    ".pdf": b"%PDF-",
}


def evidence_path(instance, filename) -> str: ...  # "<org id>/<model name>/<uuid4 hex><extension>"
def validate_upload(
    file,
) -> None: ...  # raises ValidationError for a wrong extension, wrong first bytes, or size over KT_MAX_UPLOAD_BYTES
```

```python
# hash of one audit entry
payload = json.dumps(
    {
        "seq": seq,
        "org": org_id,
        "actor": actor_id,
        "action": action,
        "object_type": object_type,
        "object_id": object_id,
        "detail": detail,
        "incident": incident_id,
        "timestamp": timestamp.isoformat(),
    },
    sort_keys=True,
    ensure_ascii=False,
    separators=(",", ":"),
)
entry_hash = sha256((prev_hash + payload).encode("utf-8")).hexdigest()
```

The first entry of an organization has an empty `prev_hash`.
`AuditEntry.save()` raises `TypeError` for an entry that exists, and `AuditEntry.delete()` always raises `TypeError`.
The queryset methods `update()` and `delete()` raise the same error.

```python
# kitchentrace/evidence/dossier.py
@dataclass(frozen=True)
class Dossier:
    incident: Incident
    hop_rows: list[HopRow]
    unresolved: list[HopRow]
    session_labels: list[str]
    hold_counts: dict[str, int]
    holds: list[HoldAction]
    notifications: list[Notification]
    evidence: list[EvidenceItem]
    audit: list[AuditEntry]
    digest: str  # SHA-256 of the canonical JSON of the fields above


class DossierBuilder:
    def __init__(self, incident: Incident): ...
    def build(self) -> Dossier: ...
```

## 12. Configuration

Built in PR-05, with later additions.

| Module | Use | Notes |
| --- | --- | --- |
| `kitchentrace.settings.base` | shared values | no `SECRET_KEY`, `DEBUG = False` |
| `kitchentrace.settings.dev` | `manage.py` default | `DEBUG = True`, a fixed development key, local hosts only |
| `kitchentrace.settings.test` | pytest | fast password hasher, files in memory |
| `kitchentrace.settings.prod` | `wsgi.py` and `asgi.py` default | reads each secret from the environment and stops without it |

| Variable | Default | Needed in production | Added in |
| --- | --- | --- | --- |
| `DJANGO_SETTINGS_MODULE` | see the table above | yes | PR-05 |
| `SECRET_KEY` | none | yes | PR-05 |
| `ALLOWED_HOSTS` | none | yes, a list with commas | PR-05 |
| `DATABASE_URL` | `sqlite:///<repo>/db.sqlite3` in dev | yes | PR-05 |
| `LOG_LEVEL` | `INFO` | no | PR-05 |
| `KT_PRIVATE_MEDIA_ROOT` | `<repo>/private_media` | yes | PR-11 |
| `KT_MAX_UPLOAD_BYTES` | `10485760` | no | PR-11 |
| `KT_SESSION_IDLE_SECONDS` | `1800` | no | PR-13 |
| `KT_OTP_REQUIRED_ROLES` | `ORG_ADMIN` | no, a list with commas | PR-13 |
| `CSRF_TRUSTED_ORIGINS` | empty | yes, behind a proxy | PR-15 |
| `SECURE_SSL_REDIRECT` | `1` in production | no | PR-15 |
| `SECURE_HSTS_SECONDS` | `31536000` in production | no | PR-15 |
| `SECRET_KEY_FALLBACKS` | empty | no, a list with commas | PR-20 |

## 13. Tests

Built in PR-06, with later additions.

| Path | Content | Database |
| --- | --- | --- |
| `tests/conftest.py` | fixtures `org`, `other_org`, `member`, `client_for`, `seeded` | yes |
| `tests/factories.py` | one `factory_boy` factory for each model | yes |
| `tests/unit/` | enums, policy, rules, graph assembly, workflows, upload rules, audit hash | no |
| `tests/services/` | one file for each service class | yes |
| `tests/views/` | policy matrix, tenant sweep, smoke, templates, form errors | yes |
| `tests/e2e/` | Playwright browser tests with the marker `e2e`. PR-14 adds the base | yes, live server |
| `tests/golden/` | recorded trace results from `main` before PR-09 | no |

```python
# tests/conftest.py
@pytest.fixture
def member(db, org):
    """Returns make(role, org=org) -> User with a membership."""


@pytest.fixture
def client_for(client):
    """Returns login(user) -> a test client with that user."""
```

`tests/views/routes.py` holds one `Route` row for each URL name.
The policy tests and the tenant tests build their cases from that table and from `POLICY`.
A PR that adds a URL also adds its row.

A factory for a child object takes the organization from its parent, so one test never mixes two organizations by accident.
