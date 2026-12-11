from django.shortcuts import get_object_or_404
from django.views.generic import TemplateView

from kitchentrace.core.enums import IncidentState
from kitchentrace.core.policy import Permission
from kitchentrace.core.views import PolicyRequiredMixin
from kitchentrace.operations.models import Lot, Meal, ServingSession


class ForwardTraceView(PolicyRequiredMixin, TemplateView):
    permission = Permission.TRACE_VIEW
    template_name = "trace/forward.html"

    def get_context_data(self, lot_id, **kwargs):
        from kitchentrace.lineage.engine import forward_trace

        lot = get_object_or_404(Lot.objects.for_org(self.org), pk=lot_id)
        return {**super().get_context_data(**kwargs), "lot": lot, "hops": forward_trace(lot.pk)}


class BackwardSessionTraceView(PolicyRequiredMixin, TemplateView):
    permission = Permission.TRACE_VIEW
    template_name = "trace/backward.html"

    def get_context_data(self, session_id, **kwargs):
        from kitchentrace.lineage.engine import backward_trace

        session = get_object_or_404(ServingSession.objects.for_org(self.org), pk=session_id)
        hops = backward_trace(session_id=session.pk)
        return {**super().get_context_data(**kwargs), "session": session, "hops": hops}


class BackwardMealTraceView(PolicyRequiredMixin, TemplateView):
    permission = Permission.TRACE_VIEW
    template_name = "trace/backward.html"

    def get_context_data(self, meal_id, **kwargs):
        from kitchentrace.lineage.engine import backward_trace

        meal = get_object_or_404(Meal.objects.for_org(self.org), pk=meal_id)
        hops = backward_trace(meal_id=meal.pk)
        return {**super().get_context_data(**kwargs), "meal": meal, "hops": hops}


class ExplorerView(PolicyRequiredMixin, TemplateView):
    """Interactive Traceability Explorer: one visual lineage, both directions."""

    permission = Permission.TRACE_VIEW
    template_name = "trace/explorer.html"

    def _selection(self):
        """The lot, session, or meal that the query string names, or None for each."""
        org = self.org
        get = self.request.GET
        try:
            if get.get("lot"):
                return Lot.objects.for_org(org).get(pk=int(get["lot"])), None, None
            if get.get("session"):
                return None, ServingSession.objects.for_org(org).get(pk=int(get["session"])), None
            if get.get("meal"):
                return None, None, Meal.objects.for_org(org).get(pk=int(get["meal"]))
        except (ValueError, Lot.DoesNotExist, ServingSession.DoesNotExist, Meal.DoesNotExist):
            pass
        return None, None, None

    def _default_lot(self):
        from kitchentrace.incidents.models import Incident

        incident = (
            Incident.objects.for_org(self.org)
            .exclude(state__in=(IncidentState.DOCUMENTED, IncidentState.FALSE_ALARM))
            .order_by("-reported_at")
            .first()
        )
        lot = incident.suspect_lots.order_by("pk").first() if incident else None
        return lot or Lot.objects.for_org(self.org).order_by("pk").first()

    def get_context_data(self, **kwargs):
        from kitchentrace.lineage.tree import backward_tree, forward_tree

        org = self.org
        lot, session, meal = self._selection()
        if lot is None and session is None and meal is None:
            lot = self._default_lot()
        direction = "forward"
        try:
            if lot is not None:
                tree = forward_tree(lot.pk)
            elif session is not None:
                tree = backward_tree(session_id=session.pk)
            else:
                tree = backward_tree(meal_id=meal.pk)
                direction = "backward"
            if session is not None or meal is not None:
                direction = "backward"
        except (Lot.DoesNotExist, ServingSession.DoesNotExist, Meal.DoesNotExist):
            tree = {"nodes": [], "edges": [], "width": 600, "height": 120, "root": ""}
        counts = {}
        for node in tree["nodes"]:
            counts[node["type"]] = counts.get(node["type"], 0) + 1
        details = {
            n["key"]: {
                "title": n["label"],
                "sub": n["sub"],
                "prov": n["provenance"],
                "basis": n["basis"],
                "rows": n["detail"],
            }
            for n in tree["nodes"]
        }
        return {
            **super().get_context_data(**kwargs),
            "tree": tree,
            "details": details,
            "counts": counts,
            "gaps": counts.get("gap", 0),
            "direction": direction,
            "sel_lot": lot,
            "sel_session": session,
            "sel_meal": meal,
            "lots": Lot.objects.for_org(org).order_by("pk")[:200],
            "sessions": ServingSession.objects.for_org(org).order_by("-date")[:100],
            "meals": Meal.objects.for_org(org).order_by("-date")[:100],
        }
