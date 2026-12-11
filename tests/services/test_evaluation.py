"""M8: fresh seed -> trace matches ground truth incl. defects; metrics complete."""

import pytest

from kitchentrace.core.wording import BANNED_PHRASES


@pytest.mark.django_db
def test_seed_trace_matches_ground_truth(seeded):
    from kitchentrace.lineage.graph import NodeKind
    from kitchentrace.lineage.service import TraceService
    from kitchentrace.operations.models import Lot, ServingSession

    pork = Lot.objects.get(proxy_code="LOT-HP-0610-A")
    s1 = ServingSession.objects.get(roster_ref="R-D1")
    gt = {s.pk for b in pork.batches.all() for m in b.meals.all() for s in m.sessions.all()}
    service = TraceService(seeded)
    found = set(service.forward([pork]).exposure.session_ids)
    assert gt <= found
    assert s1.pk in found
    back = service.backward(sessions=[s1])
    assert str(pork.pk) in {n.key.id for n in back.graph.nodes_of(NodeKind.LOT)}


@pytest.mark.django_db
def test_evaluation_command_outputs_scores(seeded, capsys):
    from django.core.management import call_command

    call_command("evaluate")
    out = capsys.readouterr().out
    for m in [
        "trace_back_accuracy",
        "false_inclusion",
        "completeness_tp_fn",
        "missing_link_types_detected",
        "dossier_reproducibility",
    ]:
        assert m in out


@pytest.mark.django_db
def test_banned_phrasing_absent():
    import pathlib

    hits = []
    for p in list(pathlib.Path("templates").rglob("*.html")) + list(
        pathlib.Path("operations").rglob("*.py")
    ):
        t = p.read_text(encoding="utf-8", errors="ignore").lower()
        for b in BANNED_PHRASES:
            if b in t:
                hits.append(f"{p}:{b}")
    assert not hits, hits
