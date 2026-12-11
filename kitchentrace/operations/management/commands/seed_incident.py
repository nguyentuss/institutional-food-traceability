"""Open the §14-pattern demo incident to REPORTED."""

from django.core.management.base import BaseCommand

from kitchentrace.accounts.models import Organization
from kitchentrace.core.enums import IncidentState
from kitchentrace.incidents.models import Incident
from kitchentrace.operations.models import Lot, ServingSession


class Command(BaseCommand):
    help = "Open demo incident INC-0610-01 (REPORTED)"

    def handle(self, *args, **opts):
        org = Organization.objects.get(name="An Phát Catering")
        pork = Lot.objects.filter(org=org, proxy_code="LOT-HP-0610-A").first()
        s1 = ServingSession.objects.filter(org=org, roster_ref="R-D1").first()
        inc, created = Incident.objects.get_or_create(
            org=org,
            title="INC-0610-01: 9 ca nôn sau S1",
            defaults={
                "case_count": 9,
                "common_meals": "Cơm trưa ca ngày",
                "common_sessions": str(s1.pk) if s1 else "",
                "sample_status": "Mẫu T1-01 đã niêm phong; chờ thu giữ",
                "suspect_lot_id": pork.pk if pork else None,
                "state": IncidentState.REPORTED,
            },
        )
        if not created:
            inc.state = IncidentState.REPORTED
            inc.suspect_lot_id = pork.pk if pork else inc.suspect_lot_id
            if s1:
                inc.common_sessions = str(s1.pk)
            inc.save()
        self.stdout.write(
            self.style.SUCCESS(f"incident {inc.pk} REPORTED suspect_lot={inc.suspect_lot_id}")
        )
