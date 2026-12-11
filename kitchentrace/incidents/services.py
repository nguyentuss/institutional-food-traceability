from collections.abc import Sequence

from django.db import transaction

from kitchentrace.core.services import TenantService
from kitchentrace.incidents.models import Incident
from kitchentrace.operations.models import Lot, Meal, ServingSession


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
