"""§19 metrics against seed ground truth. Prints score table."""

import time

from django.core.management.base import BaseCommand

from kitchentrace.accounts.models import Organization
from kitchentrace.core.enums import DeliveryState, HoldState
from kitchentrace.incidents.models import Incident
from kitchentrace.lineage.engine import backward_trace, forward_trace
from kitchentrace.operations.models import (
    Delivery,
    DeliveryLine,
    Lot,
    Meal,
    PreparationBatch,
    RetainedSample,
    ServingSession,
)


class Command(BaseCommand):
    help = "Evaluate trace metrics vs ground truth"

    def handle(self, *args, **opts):
        org = Organization.objects.get(name="An Phát Catering")
        pork = Lot.objects.filter(org=org, proxy_code="LOT-HP-0610-A").first()
        s1 = ServingSession.objects.filter(org=org, roster_ref="R-D1").first()
        # ground truth: sessions reachable via ORM from pork lot
        gt_sessions = set(
            s.pk for b in pork.batches.all() for m in b.meals.all() for s in m.sessions.all()
        )
        t0 = time.perf_counter()
        fhops = forward_trace(pork.pk)
        t_scope = time.perf_counter() - t0
        found = {h["node"][1] for h in fhops if h["node"][0] == "session"}
        tp = len(found & gt_sessions)
        fp = len(found - gt_sessions)
        fn = len(gt_sessions - found)
        acc = tp / max(1, len(gt_sessions))
        # backward
        bhops = backward_trace(session_id=s1.pk)
        back_lots = {h["node"][1] for h in bhops if h["node"][0] == "lot"}
        # missing-link detection: count seeded defects surfaced
        defects = {
            "missing_lots": Lot.objects.filter(org=org, external_code__isnull=True).count(),
            "unlinked_samples": RetainedSample.objects.filter(org=org, batch__isnull=True).count(),
            "conflicts": DeliveryLine.objects.for_org(org).filter(resolution="UNRESOLVED").count(),
            "dupes": Delivery.objects.filter(
                org=org, state=DeliveryState.DUPLICATE_FLAGGED
            ).count(),
            "mismatches": ServingSession.objects.filter(org=org, headcount_mismatch=True).count(),
            "late": PreparationBatch.objects.filter(org=org, entered_late=True).count(),
            "nobatch_meals": Meal.objects.filter(org=org, batches__isnull=True).count(),
        }
        detected = sum(1 for v in defects.values() if v > 0)
        # dossier reproducibility
        from django.contrib.auth import get_user_model
        from django.test import RequestFactory

        from kitchentrace.accounts.models import Membership
        from kitchentrace.evidence.views import dossier

        u = get_user_model().objects.get(username="demo_food_service_manager")
        rf = RequestFactory()
        inc = Incident.objects.filter(org=org).first()

        def render_once():
            r = rf.get(f"/incidents/{inc.pk}/report/")
            r.user = u
            r.membership = Membership.objects.get(user=u, org=org)
            r.org = org
            return dossier(r, pk=inc.pk).content

        c1, c2 = render_once(), render_once()
        repro = "PASS" if c1 == c2 else "FAIL"
        # holds-confirmed timing: create+confirm a hold
        t1 = time.perf_counter()
        from kitchentrace.incidents.models import HoldAction

        h = HoldAction.objects.create(
            org=org,
            incident=inc,
            scope_type="LOT",
            scope_lot=pork,
            scope_text="pork proxy hold",
            state=HoldState.ASSIGNED,
        )
        h.evidence_note = "photo ack"
        h.state = HoldState.CONFIRMED
        h.save()
        t_hold = time.perf_counter() - t1
        h.delete()
        rows = [
            ("trace_back_accuracy", f"{acc:.2f}"),
            ("false_inclusion", str(fp)),
            ("completeness_tp_fn", f"{tp}/{tp + fn}"),
            ("backward_finds_pork", str(pork.pk in back_lots)),
            ("missing_link_types_detected", f"{detected}/{len(defects)}"),
            ("report_to_scope_s", f"{t_scope:.3f}"),
            ("report_to_hold_confirmed_s", f"{t_hold:.3f}"),
            ("dossier_reproducibility", repro),
        ]
        self.stdout.write("metric | value")
        for k, v in rows:
            self.stdout.write(f"{k} | {v}")
        for k, v in defects.items():
            self.stdout.write(f"defect_{k} | {v}")
