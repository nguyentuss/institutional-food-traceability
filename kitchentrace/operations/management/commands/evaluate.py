"""§19 metrics against seed ground truth. Prints score table."""

import time

from django.core.management.base import BaseCommand

from kitchentrace.accounts.models import Organization
from kitchentrace.core.enums import HoldState
from kitchentrace.incidents.models import Incident
from kitchentrace.lineage.graph import NodeKind
from kitchentrace.lineage.service import TraceService
from kitchentrace.operations.models import Lot, ServingSession
from kitchentrace.operations.queries import ExceptionQueue


class Command(BaseCommand):
    help = "Evaluate trace metrics vs ground truth"

    def handle(self, *args, **opts):
        org = Organization.objects.get(name="An Phát Catering")
        pork = Lot.objects.filter(org=org, proxy_code="LOT-HP-0610-A").first()
        s1 = ServingSession.objects.filter(org=org, roster_ref="R-D1").first()
        # ground truth: sessions reachable via ORM from pork lot
        gt_sessions = {
            s.pk for b in pork.batches.all() for m in b.meals.all() for s in m.sessions.all()
        }
        t0 = time.perf_counter()
        forward = TraceService(org).forward([pork])
        t_scope = time.perf_counter() - t0
        found = set(forward.exposure.session_ids)
        tp = len(found & gt_sessions)
        fp = len(found - gt_sessions)
        fn = len(gt_sessions - found)
        acc = tp / max(1, len(gt_sessions))
        # backward
        backward = TraceService(org).backward(sessions=[s1])
        back_lots = {int(node.key.id) for node in backward.graph.nodes_of(NodeKind.LOT)}
        # missing-link detection: count seeded defects surfaced
        defects = ExceptionQueue(org).counts()
        detected = sum(1 for v in defects.values() if v > 0)
        # dossier reproducibility
        from django.contrib.auth import get_user_model
        from django.test import RequestFactory

        from kitchentrace.accounts.models import Membership
        from kitchentrace.evidence.views import DossierView

        u = get_user_model().objects.get(username="demo_food_service_manager")
        rf = RequestFactory()
        inc = Incident.objects.filter(org=org).first()

        def render_once():
            r = rf.get(f"/incidents/{inc.pk}/report/")
            r.user = u
            r.membership = Membership.objects.get(user=u, org=org)
            r.org = org
            return DossierView.as_view()(r, pk=inc.pk).content

        c1, c2 = render_once(), render_once()
        repro = "PASS" if c1 == c2 else "FAIL"
        # holds-confirmed timing: create+confirm a hold
        t1 = time.perf_counter()
        from kitchentrace.incidents.models import HoldAction

        h = HoldAction.objects.create(
            org=org,
            incident=inc,
            scope_lot=pork,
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
