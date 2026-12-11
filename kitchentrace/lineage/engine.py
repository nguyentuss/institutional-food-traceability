"""Pure-Python lineage traversal. Never drops Missing links — emits gap nodes."""

from kitchentrace.core.enums import DeliveryState, Provenance
from kitchentrace.lineage.provenance import GAP_STATES


def _hop(node, provenance, basis):
    return {"node": node, "provenance": provenance, "basis": basis}


def lot_label(lot):
    code = lot.external_code or lot.proxy_code or f"LOT-{lot.pk}"
    prov = Provenance.MISSING if not lot.external_code else Provenance.CONFIRMED
    return code, prov


def forward_trace(lot_id):
    """lot -> batches -> meals -> sessions -> locations/groups. Returns list of hop dicts."""
    from kitchentrace.operations.models import Lot

    lot = Lot.objects.select_related("product", "supplier").get(pk=lot_id)
    code, prov = lot_label(lot)
    hops = [
        _hop(
            ("lot", lot.pk, code),
            prov,
            "proxy (no supplier lot)" if prov == Provenance.MISSING else "supplier lot",
        )
    ]
    for use in lot.batch_uses.select_related("batch").all():
        b = use.batch
        hops.append(
            _hop(("batch", b.pk, b.dish), use.provenance, use.basis or f"lot {code} -> batch")
        )
        for mb in b.meal_batches.select_related("meal").all():
            m = mb.meal
            mprov = Provenance.PROBABLE if b.entered_late else Provenance.CONFIRMED
            hops.append(_hop(("meal", m.pk, m.name), mprov, f"batch {b.dish} in meal"))
            for sm in m.session_meals.select_related("session", "session__location").all():
                s = sm.session
                sprov = Provenance.UNCERTAIN if s.headcount_mismatch else Provenance.CONFIRMED
                hops.append(_hop(("session", s.pk, str(s)), sprov, f"meal {m.name} served"))
                hops.append(
                    _hop(
                        ("group", s.pk, s.roster_ref or f"headcount:{s.headcount}"),
                        Provenance.MISSING if not s.roster_ref else sprov,
                        "roster link" if s.roster_ref else "headcount-only, no roster",
                    )
                )
    return hops


def backward_trace(session_id=None, meal_id=None):
    """session/meal -> lots -> deliveries -> suppliers. Returns list of hop dicts."""
    from kitchentrace.operations.models import Meal, ServingSession

    hops = []
    meals = []
    session = None
    if session_id is not None:
        session = ServingSession.objects.prefetch_related("meals").get(pk=session_id)
        meals = list(session.meals.all())
        hops.append(
            _hop(
                ("session", session.pk, str(session)),
                Provenance.UNCERTAIN if session.headcount_mismatch else Provenance.CONFIRMED,
                "starting session",
            )
        )
    elif meal_id is not None:
        meals = [Meal.objects.get(pk=meal_id)]
        hops.append(
            _hop(("meal", meals[0].pk, meals[0].name), Provenance.CONFIRMED, "starting meal")
        )
    else:
        raise ValueError("session_id or meal_id required")
    if not meals:
        hops.append(_hop(("gap", 0, "no meals bound"), Provenance.MISSING, "session has no meals"))
    for m in meals:
        hops.append(
            _hop(
                ("meal", m.pk, m.name), Provenance.CONFIRMED, "in session" if session else "target"
            )
        )
        batches = list(m.batches.all())
        if not batches:
            hops.append(
                _hop(
                    ("gap", m.pk, f"meal {m.name} has no batches"),
                    Provenance.MISSING,
                    "unlinked meal",
                )
            )
        for b in batches:
            uses = list(b.lot_uses.select_related("lot", "lot__supplier", "lot__product").all())
            if not uses:
                hops.append(
                    _hop(
                        ("gap", b.pk, f"batch {b.dish} has no lots"),
                        Provenance.MISSING,
                        "missing transfer/use",
                    )
                )
                continue
            for use in uses:
                lot = use.lot
                code, lprov = lot_label(lot)
                prov = use.provenance if use.provenance != Provenance.CONFIRMED else lprov
                if b.entered_late and prov == Provenance.CONFIRMED:
                    prov = Provenance.PROBABLE
                hops.append(_hop(("lot", lot.pk, code), prov, use.basis or "batch use"))
                dl = lot.delivery_lines.select_related("delivery", "delivery__supplier").first()
                if dl is None:
                    hops.append(
                        _hop(
                            ("gap", lot.pk, f"lot {code} has no delivery"),
                            Provenance.MISSING,
                            "no delivery line",
                        )
                    )
                else:
                    d = dl.delivery
                    cprov = (
                        Provenance.CONFLICTING
                        if dl.resolution == "UNRESOLVED"
                        or d.state == DeliveryState.DUPLICATE_FLAGGED
                        else Provenance.CONFIRMED
                    )
                    hops.append(_hop(("delivery", d.pk, str(d)), cprov, f"invoice {d.invoice_ref}"))
                    hops.append(
                        _hop(
                            ("supplier", d.supplier.pk, d.supplier.canonical_name),
                            Provenance.CONFIRMED,
                            "delivery source",
                        )
                    )
    return hops


def exposure_scope(lot_id):
    """Distinct session ids + group refs exposed to a lot."""
    hops = forward_trace(lot_id)
    sessions = sorted({h["node"][1] for h in hops if h["node"][0] == "session"})
    return {
        "sessions": sessions,
        "hop_count": len(hops),
        "has_gaps": any(h["provenance"] in GAP_STATES for h in hops),
    }
