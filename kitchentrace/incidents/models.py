from django.conf import settings
from django.db import models
from django.utils import timezone

from kitchentrace.accounts.models import Organization, OrgManager
from kitchentrace.core.literals import HOLD_STATES, INCIDENT_STATES, NOTIF_AUDIENCES


class Incident(models.Model):
    objects = OrgManager()
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="incidents")
    title = models.CharField(max_length=300)
    state = models.CharField(
        max_length=24, choices=[(s, s) for s in INCIDENT_STATES], default="REPORTED"
    )
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    reported_at = models.DateTimeField(default=timezone.now)
    case_count = models.PositiveIntegerField(default=1)
    common_meals = models.TextField(blank=True)
    common_sessions = models.TextField(blank=True)
    sample_status = models.TextField(blank=True)
    cause = models.TextField(blank=True)
    corrective_list = models.TextField(blank=True)
    false_alarm_reason = models.TextField(blank=True)
    suspect_lot_id = models.PositiveIntegerField(null=True, blank=True)

    def __str__(self):
        return f"{self.title} [{self.state}]"


class HoldAction(models.Model):
    objects = OrgManager()
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="holds")
    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name="holds")
    scope_type = models.CharField(max_length=20, default="LOT")
    scope_lot = models.ForeignKey(
        "operations.Lot", on_delete=models.SET_NULL, null=True, blank=True
    )
    scope_batch = models.ForeignKey(
        "operations.PreparationBatch", on_delete=models.SET_NULL, null=True, blank=True
    )
    scope_text = models.CharField(max_length=300, blank=True)
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    deadline = models.DateTimeField(null=True, blank=True)
    state = models.CharField(
        max_length=24, choices=[(s, s) for s in HOLD_STATES], default="PENDING"
    )
    evidence = models.ImageField(upload_to="holds/", null=True, blank=True)
    evidence_note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def is_overdue(self):
        from django.utils import timezone as tz

        return (
            self.deadline
            and tz.now() > self.deadline
            and self.state not in ("CONFIRMED", "RESOLVED")
        )

    def maybe_escalate(self):
        if self.is_overdue() and self.state != "ESCALATED":
            self.state = "ESCALATED"
            self.save(update_fields=["state"])
            return True
        return False

    def __str__(self):
        return f"Hold {self.scope_text or self.scope_type} [{self.state}]"


class Notification(models.Model):
    objects = OrgManager()
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="notifications")
    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name="notifications")
    audience = models.CharField(max_length=20, choices=[(a, a) for a in NOTIF_AUDIENCES])
    subject = models.CharField(max_length=300)
    body = models.TextField()
    why = models.TextField(blank=True)
    what_next = models.TextField(blank=True)
    by_when = models.CharField(max_length=200, blank=True)
    evidence_ref = models.CharField(max_length=300, blank=True)
    state_at_send = models.CharField(max_length=24)
    sent_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    sent_at = models.DateTimeField(default=timezone.now)
    simulated_external = models.BooleanField(default=False)


class IncidentTask(models.Model):
    objects = OrgManager()
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="tasks")
    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name="tasks")
    hold = models.ForeignKey(
        HoldAction, on_delete=models.SET_NULL, null=True, blank=True, related_name="tasks"
    )
    title = models.CharField(max_length=300)
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    deadline = models.DateTimeField(null=True, blank=True)
    state = models.CharField(
        max_length=24, choices=[(s, s) for s in HOLD_STATES], default="PENDING"
    )
