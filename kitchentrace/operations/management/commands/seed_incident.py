"""Open the §14-pattern demo incident to REPORTED."""

from typing import Any

from django.core.management.base import BaseCommand

from kitchentrace.accounts.models import Organization
from kitchentrace.core.enums import IncidentState
from kitchentrace.incidents.models import Incident
from kitchentrace.operations.models import Lot, Meal, ServingSession


class Command(BaseCommand):
    help = "Open demo incident INC-0610-01 (REPORTED)"

    def handle(self, *args: Any, **opts: Any) -> None:
        org = Organization.objects.get(name="An Phát Catering")
        pork = Lot.objects.filter(org=org, proxy_code="LOT-HP-0610-A").first()
        s1 = ServingSession.objects.filter(org=org, roster_ref="R-D1").first()
        lunch = Meal.objects.filter(org=org, name="Cơm trưa ca ngày").first()
        inc, created = Incident.objects.get_or_create(
            org=org,
            title="INC-0610-01: 9 ca nôn sau S1",
            defaults={
                "case_count": 9,
                "sample_status": "Mẫu T1-01 đã niêm phong; chờ thu giữ",
                "state": IncidentState.REPORTED,
            },
        )
        if not created:
            inc.state = IncidentState.REPORTED
            inc.save()
        if pork:
            inc.suspect_lots.add(pork)
        if s1:
            inc.common_sessions.add(s1)
        if lunch:
            inc.common_meals.add(lunch)
        self.stdout.write(
            self.style.SUCCESS(
                f"incident {inc.pk} REPORTED suspect_lot={pork.pk if pork else None}"
            )
        )
