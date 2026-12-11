from collections.abc import Sequence
from datetime import datetime

from django.core.files.uploadedfile import UploadedFile
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from kitchentrace.accounts.models import Organization, User
from kitchentrace.core.enums import Audience, EvidenceKind, HoldState, IncidentState, LotStatus
from kitchentrace.core.errors import IllegalTransition, NotificationBlocked
from kitchentrace.core.services import TenantService
from kitchentrace.evidence.audit import AuditLog
from kitchentrace.evidence.models import EvidenceItem
from kitchentrace.incidents.models import HoldAction, Incident, Notification
from kitchentrace.incidents.notifiers import Notifier, SimulatedNotifier, text_for
from kitchentrace.incidents.workflow import HoldWorkflow, IncidentWorkflow
from kitchentrace.lineage.service import TraceResult
from kitchentrace.operations.models import Lot, Meal, PreparationBatch, ServingSession


class IncidentService(TenantService):
    @transaction.atomic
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
    ) -> Incident:
        incident = Incident.objects.create(
            org=self.org,
            title=title,
            case_count=case_count,
            reported_by=self.actor,
            common_meals_note=common_meals_note,
            sample_status=sample_status,
        )
        incident.suspect_lots.set(suspect_lots)
        incident.common_sessions.set(common_sessions)
        incident.common_meals.set(common_meals)
        self.audit.record("incident.create", incident, detail=title, incident=incident)
        return incident

    @transaction.atomic
    def transition(
        self,
        incident: Incident,
        target: IncidentState,
        *,
        cause: str | None = None,
        corrective_list: str | None = None,
        false_alarm_reason: str | None = None,
        lab_note: str | None = None,
    ) -> Incident:
        """Sets the given text fields and moves the state. A blocked step rolls back every write."""
        source = incident.state
        for field, value in (
            ("cause", cause),
            ("corrective_list", corrective_list),
            ("false_alarm_reason", false_alarm_reason),
        ):
            if value is not None:
                setattr(incident, field, value)
        if lab_note:
            EvidenceItem.objects.create(
                org=self.org,
                source="lab",
                uploader=self.actor,
                kind=EvidenceKind.LAB,
                incident=incident,
                note=lab_note,
            )
        IncidentWorkflow(incident).apply(target)
        incident.save()
        self.audit.record(
            f"incident {source}->{target}", incident, detail=incident.title, incident=incident
        )
        return incident


class HoldService(TenantService):
    @transaction.atomic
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
    ) -> HoldAction:
        hold = HoldAction.objects.create(
            org=self.org,
            incident=incident,
            scope_lot=scope_lot,
            scope_batch=scope_batch,
            scope_meal=scope_meal,
            scope_note=scope_note,
            assignee=assignee,
            deadline=deadline,
            state=HoldState.ASSIGNED if assignee else HoldState.PENDING,
        )
        if scope_lot is not None:
            Lot.objects.for_org(self.org).filter(pk=scope_lot.pk).update(status=LotStatus.HELD)
            scope_lot.status = LotStatus.HELD
        self.audit.record(
            "hold.create", hold, detail=hold.scope_label or str(hold.scope_kind), incident=incident
        )
        return hold

    def scope_to_hold(
        self, incident: Incident, result: TraceResult
    ) -> tuple[list[Lot], list[PreparationBatch]]:
        """The suspect lots and the exposed batches that no open or confirmed hold covers yet."""
        covered = HoldAction.objects.for_org(self.org).filter(
            incident=incident, state__in=[*HoldState.OPEN, HoldState.CONFIRMED]
        )
        held_lots = set(covered.exclude(scope_lot=None).values_list("scope_lot_id", flat=True))
        held_batches = set(
            covered.exclude(scope_batch=None).values_list("scope_batch_id", flat=True)
        )
        lots = [lot for lot in incident.suspect_lots.order_by("pk") if lot.pk not in held_lots]
        batches = list(
            PreparationBatch.objects.for_org(self.org)
            .filter(pk__in=set(result.exposure.batch_ids) - held_batches)
            .order_by("pk")
        )
        return lots, batches

    @transaction.atomic
    def place_for_scope(
        self,
        incident: Incident,
        result: TraceResult,
        *,
        assignee: User | None,
        deadline: datetime | None,
    ) -> list[HoldAction]:
        """One hold for each suspect lot and each exposed batch. A scope that has a hold stays out."""
        lots, batches = self.scope_to_hold(incident, result)
        holds = [
            self.place(incident, scope_lot=lot, assignee=assignee, deadline=deadline)
            for lot in lots
        ]
        holds += [
            self.place(incident, scope_batch=batch, assignee=assignee, deadline=deadline)
            for batch in batches
        ]
        return holds

    @transaction.atomic
    def confirm(
        self, hold: HoldAction, *, note: str = "", file: UploadedFile | None = None
    ) -> HoldAction:
        note = note.strip()
        if not (note or file):
            raise IllegalTransition(_("Cần ghi chú hoặc ảnh minh chứng để xác nhận lệnh giữ."))
        HoldWorkflow(hold).apply(HoldState.CONFIRMED)
        if file:
            hold.evidence_file = file
        hold.evidence_note = note
        hold.confirmed_by = self.actor
        hold.confirmed_at = timezone.now()
        hold.save()
        self.audit.record("hold.confirmed", hold, detail=note[:200], incident=hold.incident)
        return hold

    @transaction.atomic
    def release(self, hold: HoldAction, *, note: str) -> HoldAction:
        note = note.strip()
        if not note:
            raise IllegalTransition(_("Cần ghi chú khi gỡ lệnh giữ."))
        HoldWorkflow(hold).apply(HoldState.RESOLVED)
        hold.save(update_fields=["state"])
        lot = hold.scope_lot
        if lot is not None:
            still_held = (
                HoldAction.objects.for_org(self.org)
                .filter(scope_lot=lot, state__in=[*HoldState.OPEN, HoldState.CONFIRMED])
                .exists()
            )
            if not still_held:
                Lot.objects.for_org(self.org).filter(pk=lot.pk).update(status=LotStatus.AVAILABLE)
        self.audit.record("hold.released", hold, detail=note[:200], incident=hold.incident)
        return hold

    @staticmethod
    def escalate_overdue(now: datetime | None = None) -> int:
        """Escalates each overdue hold of each organization. A second run finds none."""
        now = now or timezone.now()
        candidates = (
            HoldAction.objects.overdue(now)
            .filter(state__in=[HoldState.PENDING, HoldState.ASSIGNED])
            .values_list("pk", flat=True)
        )
        count = 0
        for pk in list(candidates):
            with transaction.atomic():
                hold = (
                    HoldAction.objects.select_for_update()
                    .select_related("incident", "org")
                    .get(pk=pk)
                )
                workflow = HoldWorkflow(hold, now=now)
                if not workflow.can(HoldState.ESCALATED):
                    continue
                workflow.apply(HoldState.ESCALATED)
                hold.save(update_fields=["state"])
                AuditLog(org=hold.org, actor=None).record(
                    "hold.escalated", hold, detail="overdue -> ESCALATED", incident=hold.incident
                )
                count += 1
        return count


class NotificationService(TenantService):
    def __init__(self, *, org: Organization, actor: User, notifier: Notifier | None = None) -> None:
        super().__init__(org=org, actor=actor)
        self.notifier = notifier or SimulatedNotifier()

    def preview(self, incident: Incident, audience: Audience) -> tuple[str, str]:
        return text_for(audience, IncidentState(incident.state))

    @transaction.atomic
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
    ) -> Notification:
        unmet = IncidentWorkflow(incident).notify_blockers(audience)
        if unmet:
            raise NotificationBlocked(unmet)
        default_subject, default_body = self.preview(incident, audience)
        notification = Notification.objects.create(
            org=self.org,
            incident=incident,
            audience=audience,
            subject=subject or default_subject,
            body=body or default_body,
            why=why,
            what_next=what_next,
            by_when=by_when,
            evidence_ref=evidence_ref,
            state_at_send=incident.state,
            sent_by=self.actor,
        )
        self.notifier.deliver(notification)
        self.audit.record(
            f"notify.{audience}",
            notification,
            detail=f"sent at {incident.state}"
            + (" (SIMULATED external)" if notification.simulated_external else ""),
            incident=incident,
        )
        return notification
