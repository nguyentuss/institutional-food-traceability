"""Visual track: nested trees preserve engine truth + layout sane; explorer renders."""

import pytest


@pytest.mark.django_db
def test_forward_tree_structure(seeded):
    from kitchentrace.lineage.engine import forward_trace
    from kitchentrace.lineage.tree import forward_tree
    from kitchentrace.operations.models import Lot

    pork = Lot.objects.get(proxy_code="LOT-HP-0610-A")
    t = forward_tree(pork.pk)
    assert t["root"] == f"lot:{pork.pk}"
    types = {n["type"] for n in t["nodes"]}
    assert {"lot", "batch", "meal", "session", "group"} <= types
    # every engine session reachable appears in tree
    eng_sessions = {h["node"][1] for h in forward_trace(pork.pk) if h["node"][0] == "session"}
    tree_sessions = {int(n["key"].split(":")[1]) for n in t["nodes"] if n["type"] == "session"}
    assert eng_sessions <= tree_sessions
    # layout: children right of parents, edges reference real keys
    keys = {n["key"] for n in t["nodes"]}
    for n in t["nodes"]:
        for ch in n["children"]:
            assert ch["x"] > n["x"]
    for e in t["edges"]:
        assert e["fkey"] in keys
        assert e["tkey"] in keys
    assert t["width"] > 400
    assert t["height"] > 60


@pytest.mark.django_db
def test_backward_tree_gaps(seeded):
    from kitchentrace.lineage.tree import backward_tree
    from kitchentrace.operations.models import ServingSession

    s1 = ServingSession.objects.get(roster_ref="R-D1")
    t = backward_tree(session_id=s1.pk)
    assert t["root"] == f"session:{s1.pk}"
    assert any(n["type"] == "supplier" for n in t["nodes"])
    assert any(n["type"] == "lot" and n["provenance"] == "MISSING" for n in t["nodes"])


@pytest.mark.django_db
def test_explorer_renders(client_for, seeded):
    from django.contrib.auth import get_user_model

    from kitchentrace.operations.models import Lot

    c = client_for(get_user_model().objects.get(username="demo_incident_manager"))
    pork = Lot.objects.get(proxy_code="LOT-HP-0610-A")
    r = c.get(f"/trace/?lot={pork.pk}")
    assert r.status_code == 200
    h = r.content.decode()
    assert "<svg" in h
    assert "treedata" in h
    assert "lineage" in h.lower()
    assert f"lot:{pork.pk}" in h
    r2 = c.get("/trace/")
    assert r2.status_code == 200
    assert "<svg" in r2.content.decode()


@pytest.mark.django_db
def test_tree_engine_parity_everywhere(seeded):
    """Tree shows every engine hop (nothing missing, nothing contradicting).

    The engine's backward_trace omits batch hops (meal -> lots directly), while the
    tree renders the batch level explicitly from MealBatch links. So parity is:
    engine (type,id,prov) SUBSET of tree, shared keys agree on provenance, and every
    tree-extra node is a batch reached via a real MealBatch relation.
    """
    from kitchentrace.lineage.engine import backward_trace, forward_trace
    from kitchentrace.lineage.tree import backward_tree, forward_tree
    from kitchentrace.operations.models import Lot, Meal, MealBatch, ServingSession

    def check(eng_hops, tree_nodes, label):
        eng = {
            (h["node"][0], h["node"][1], h["provenance"]) for h in eng_hops if h["node"][0] != "gap"
        }
        tree = {
            (n["type"], int(n["key"].split(":")[1]), n["provenance"])
            for n in tree_nodes
            if n["type"] != "gap"
        }
        assert eng <= tree, f"{label} missing engine hops: {eng - tree}"
        shared = {(t, i) for (t, i, p) in eng} & {(t, i) for (t, i, p) in tree}
        eprov = {(t, i): p for (t, i, p) in eng}
        tprov = {(t, i): p for (t, i, p) in tree}
        assert all(eprov[k] == tprov[k] for k in shared), f"{label} prov conflict"
        extra = tree - eng
        assert all(t == "batch" for (t, i, p) in extra), f"{label} non-batch extras: {extra}"
        mids = {m.pk for m in Meal.objects.all()}
        bids = {b.batch_id for b in MealBatch.objects.filter(meal_id__in=mids)}
        assert all(i in bids for (t, i, p) in extra), f"{label} invented batches: {extra}"

    for lot in Lot.objects.all():
        check(forward_trace(lot.pk), forward_tree(lot.pk)["nodes"], f"forward lot {lot.pk}")
    for s in ServingSession.objects.all():
        check(
            backward_trace(session_id=s.pk),
            backward_tree(session_id=s.pk)["nodes"],
            f"backward session {s.pk}",
        )
    for m in Meal.objects.all():
        check(
            backward_trace(meal_id=m.pk),
            backward_tree(meal_id=m.pk)["nodes"],
            f"backward meal {m.pk}",
        )
