from datetime import datetime
from typing import Any, Self

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.signals import m2m_changed
from django.dispatch import receiver
from django.utils import timezone

from kitchentrace.core.enums import Audience, HoldState, IncidentState, ScopeKind
from kitchentrace.core.models import CrossOrgLink, TenantModel, TenantQuerySet
from kitchentrace.evidence.storage import evidence_path, private_storage


class Incident(TenantModel):
    title = models.CharField(max_length=300)
    state = models.CharField(
        max_length=24, choices=IncidentState.choices, default=IncidentState.REPORTED
    )
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    reported_at = models.DateTimeField(default=timezone.now)
    case_count = models.PositiveIntegerField(default=1)
    suspect_lots = models.ManyToManyField("operations.Lot", blank=True, related_name="incidents")
    common_sessions = models.ManyToManyField(
        "operations.ServingSession", blank=True, related_name="incidents"
    )
    common_meals = models.ManyToManyField("operations.Meal", blank=True, related_name="incidents")
    common_meals_note = models.TextField(blank=True)
    sample_status = models.TextField(blank=True)
    cause = models.TextField(blank=True)
    corrective_list = models.TextField(blank=True)
    false_alarm_reason = models.TextField(blank=True)

    def __str__(self) -> str:
        return f"{self.title} [{self.state}]"


def _refuse_cross_org(
    sender: type[models.Model],
    instance: Incident,
    action: str,
    model: type[models.Model],
    pk_set: set[int] | None,
    **kwargs: Any,
) -> None:
    """The three relations of `Incident` have no model class of their own, so check each add here."""
    if action != "pre_add" or not pk_set:
        return
    if model._base_manager.filter(pk__in=pk_set).exclude(org_id=instance.org_id).exists():
        raise CrossOrgLink(f"{sender._meta.label} links rows of different organizations")


for _relation in (Incident.suspect_lots, Incident.common_sessions, Incident.common_meals):
    receiver(m2m_changed, sender=_relation.through)(_refuse_cross_org)


class HoldActionQuerySet(TenantQuerySet):
    def open(self) -> Self:
        return self.filter(state__in=HoldState.OPEN)

    def overdue(self, now: datetime) -> Self:
        return self.open().filter(deadline__lt=now)


class HoldAction(TenantModel):
    objects = HoldActionQuerySet.as_manager()  # type: ignore[misc]  # a manager override

    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name="holds")
    scope_lot = models.ForeignKey(
        "operations.Lot",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="holds",
    )
    scope_batch = models.ForeignKey(
        "operations.PreparationBatch",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="holds",
    )
    scope_meal = models.ForeignKey(
        "operations.Meal",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="holds",
    )
    scope_note = models.CharField(max_length=300, blank=True)
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_holds",
    )
    deadline = models.DateTimeField(null=True, blank=True)
    state = models.CharField(max_length=24, choices=HoldState.choices, default=HoldState.PENDING)
    evidence_file = models.FileField(
        upload_to=evidence_path, storage=private_storage, null=True, blank=True
    )
    evidence_note = models.TextField(blank=True)
    confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    confirmed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(scope_lot__isnull=True, scope_batch__isnull=True)
                    | Q(scope_lot__isnull=True, scope_meal__isnull=True)
                    | Q(scope_batch__isnull=True, scope_meal__isnull=True)
                ),
                name="hold_one_scope",
            ),
            models.CheckConstraint(
                condition=(
                    Q(scope_lot__isnull=False)
                    | Q(scope_batch__isnull=False)
                    | Q(scope_meal__isnull=False)
                    | ~Q(scope_note="")
                ),
                name="hold_has_scope",
            ),
        ]

    @property
    def scope_kind(self) -> ScopeKind:
        if self.scope_lot_id:
            return ScopeKind.LOT
        if self.scope_batch_id:
            return ScopeKind.BATCH
        if self.scope_meal_id:
            return ScopeKind.MEAL
        return ScopeKind.NOTE

    @property
    def scope_label(self) -> str:
        target = self.scope_lot or self.scope_batch or self.scope_meal
        return str(target) if target else self.scope_note

    @property
    def is_overdue(self) -> bool:
        return bool(
            self.deadline and timezone.now() > self.deadline and self.state in HoldState.OPEN
        )

    def __str__(self) -> str:
        return f"Hold {self.scope_label or self.scope_kind} [{self.state}]"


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
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    sent_at = models.DateTimeField(default=timezone.now)
    simulated_external = models.BooleanField(default=False)
