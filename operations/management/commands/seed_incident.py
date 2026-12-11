"""Open the \u00a714-pattern demo incident to REPORTED."""

from django.core.management.base import BaseCommand

from accounts.models import Organization
from incidents.models import Incident
from operations.models import Lot, ServingSession


class Command(BaseCommand):
    help = "Open demo incident INC-0610-01 (REPORTED)"

    def handle(self, *args, **opts):
        org = Organization.objects.get(name="An Ph\u00e1t Catering")
        pork = Lot.objects.filter(org=org, proxy_code="LOT-HP-0610-A").first()
        s1 = ServingSession.objects.filter(org=org, roster_ref="R-D1").first()
        inc, created = Incident.objects.get_or_create(
            org=org,
            title="INC-0610-01: 9 ca n\u00f4n sau S1",
            defaults={
                "case_count": 9,
                "common_meals": "C\u01a1m tr\u01b0a ca ng\u00e0y",
                "common_sessions": str(s1.pk) if s1 else "",
                "sample_status": "M\u1eabu T1-01 \u0111\u00e3 ni\u00eam phong; ch\u1edd thu gi\u1eef",
                "suspect_lot_id": pork.pk if pork else None,
                "state": "REPORTED",
            },
        )
        if not created:
            inc.state = "REPORTED"
            inc.suspect_lot_id = pork.pk if pork else inc.suspect_lot_id
            if s1:
                inc.common_sessions = str(s1.pk)
            inc.save()
        self.stdout.write(
            self.style.SUCCESS(f"incident {inc.pk} REPORTED suspect_lot={inc.suspect_lot_id}")
        )
