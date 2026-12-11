from typing import Any

from django.shortcuts import get_object_or_404
from django.views.generic import TemplateView

from kitchentrace.core.enums import IncidentState
from kitchentrace.core.policy import Permission
from kitchentrace.core.views import PolicyRequiredMixin
from kitchentrace.lineage.layout import TreeLayout
from kitchentrace.lineage.presenters import HopTable
from kitchentrace.lineage.service import TraceService
from kitchentrace.operations.models import Lot, Meal, ServingSession


class ForwardTraceView(PolicyRequiredMixin, TemplateView):
    permission = Permission.TRACE_VIEW
    template_name = "trace/forward.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        lot = get_object_or_404(
            Lot.objects.for_org(self.org).select_related("product", "supplier"),
            pk=self.kwargs["lot_id"],
        )
        hops = HopTable(TraceService(self.org).forward([lot])).rows()
        return {**super().get_context_data(**kwargs), "lot": lot, "hops": hops}


class BackwardSessionTraceView(PolicyRequiredMixin, TemplateView):
    permission = Permission.TRACE_VIEW
    template_name = "trace/backward.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        session = get_object_or_404(
            ServingSession.objects.for_org(self.org).select_related("location"),
            pk=self.kwargs["session_id"],
        )
        hops = HopTable(TraceService(self.org).backward(sessions=[session])).rows()
        return {**super().get_context_data(**kwargs), "session": session, "hops": hops}


class BackwardMealTraceView(PolicyRequiredMixin, TemplateView):
    permission = Permission.TRACE_VIEW
    template_name = "trace/backward.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        meal = get_object_or_404(Meal.objects.for_org(self.org), pk=self.kwargs["meal_id"])
        hops = HopTable(TraceService(self.org).backward(meals=[meal])).rows()
        return {**super().get_context_data(**kwargs), "meal": meal, "hops": hops}


class ExplorerView(PolicyRequiredMixin, TemplateView):
    """Interactive Traceability Explorer: one visual lineage, both directions."""

    permission = Permission.TRACE_VIEW
    template_name = "trace/explorer.html"

    def _selection(self) -> tuple[Lot | None, ServingSession | None, Meal | None]:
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

    def _default_lot(self) -> Lot | None:
        from kitchentrace.incidents.models import Incident

        incident = (
            Incident.objects.for_org(self.org)
            .exclude(state__in=(IncidentState.DOCUMENTED, IncidentState.FALSE_ALARM))
            .order_by("-reported_at")
            .first()
        )
        lot = incident.suspect_lots.order_by("pk").first() if incident else None
        return lot or Lot.objects.for_org(self.org).order_by("pk").first()

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        org = self.org
        lot, session, meal = self._selection()
        if lot is None and session is None and meal is None:
            lot = self._default_lot()
        service = TraceService(org)
        if lot is not None:
            result = service.forward([lot])
        elif session is not None:
            result = service.backward(sessions=[session])
        elif meal is not None:
            result = service.backward(meals=[meal])
        else:
            result = None
        tree: dict[str, Any] = (
            TreeLayout(result).compute()
            if result
            else {"nodes": [], "edges": [], "width": 600, "height": 120, "root": ""}
        )
        counts: dict[str, int] = {}
        for node in tree["nodes"]:
            counts[node["type"]] = counts.get(node["type"], 0) + 1
        # The keyboard moves between nodes by column and by row, so each node carries both.
        columns = sorted({n["x"] for n in tree["nodes"]})
        seen = dict.fromkeys(columns, 0)
        for node in sorted(tree["nodes"], key=lambda n: (n["x"], n["y"])):
            node["col"] = columns.index(node["x"])
            node["row"] = seen[node["x"]]
            seen[node["x"]] += 1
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
            "table": HopTable(result).rows() if result else [],
            "details": details,
            "counts": counts,
            "gaps": counts.get("gap", 0),
            "direction": result.direction if result else "forward",
            "sel_lot": lot,
            "sel_session": session,
            "sel_meal": meal,
            "lots": Lot.objects.for_org(org).select_related("product").order_by("pk")[:200],
            "sessions": ServingSession.objects.for_org(org)
            .select_related("location")
            .order_by("-date")[:100],
            "meals": Meal.objects.for_org(org).order_by("-date")[:100],
        }
