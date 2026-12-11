"""M8: fresh seed -> trace matches ground truth incl. defects; metrics complete."""

import pytest


@pytest.mark.django_db
def test_seed_trace_matches_ground_truth(seeded):
    from kitchentrace.lineage.engine import backward_trace, forward_trace
    from kitchentrace.operations.models import Lot, ServingSession

    pork = Lot.objects.get(proxy_code="LOT-HP-0610-A")
    s1 = ServingSession.objects.get(roster_ref="R-D1")
    gt = set(s.pk for b in pork.batches.all() for m in b.meals.all() for s in m.sessions.all())
    found = {h["node"][1] for h in forward_trace(pork.pk) if h["node"][0] == "session"}
    assert gt <= found and s1.pk in found
    back_lots = {h["node"][1] for h in backward_trace(session_id=s1.pk) if h["node"][0] == "lot"}
    assert pork.pk in back_lots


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

    bad = ["contaminated", "safe to eat", "food poisoning confirmed", "guilty"]
    hits = []
    for p in list(pathlib.Path("templates").rglob("*.html")) + list(
        pathlib.Path("operations").rglob("*.py")
    ):
        t = p.read_text(encoding="utf-8", errors="ignore").lower()
        for b in bad:
            if b in t:
                hits.append(f"{p}:{b}")
    assert not hits, hits
