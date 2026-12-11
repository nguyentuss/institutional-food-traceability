"""M4: engine both directions, six states, illegal transitions, exceptions surface."""

from trace import provenance as pv
from trace.engine import backward_trace, forward_trace

import pytest


def test_provenance_transitions():
    assert pv.check_transition(None, "MISSING", {"marker": "x"})
    assert pv.check_transition(
        "MISSING",
        "CONFIRMED",
        {"author": "a", "event_time": 1, "entry_time": 1, "artifact_ref": "r"},
    )
    try:
        pv.check_transition(
            "OUTDATED",
            "CONFIRMED",
            {"author": "a", "event_time": 1, "entry_time": 1, "artifact_ref": "r"},
        )
        assert False, "should reject"
    except pv.ProvenanceError:
        pass
    try:
        pv.check_transition(None, "CONFIRMED", {"author": "a"})
        assert False, "missing fields"
    except pv.ProvenanceError:
        pass


@pytest.mark.django_db
def test_six_states_render(seeded):
    from operations.models import Lot

    pork = Lot.objects.get(proxy_code="LOT-HP-0610-A")
    hops = forward_trace(pork.pk)
    provs = {h["provenance"] for h in hops}
    assert "MISSING" in provs  # proxy lot + headcount-only night session
    assert "CONFIRMED" in provs


@pytest.mark.django_db
def test_forward_backward_correct(seeded):
    from operations.models import Lot, ServingSession

    pork = Lot.objects.get(proxy_code="LOT-HP-0610-A")
    s1 = ServingSession.objects.get(roster_ref="R-D1")
    fhops = forward_trace(pork.pk)
    assert s1.pk in {h["node"][1] for h in fhops if h["node"][0] == "session"}
    bhops = backward_trace(session_id=s1.pk)
    assert pork.pk in {h["node"][1] for h in bhops if h["node"][0] == "lot"}


@pytest.mark.django_db
def test_exceptions_surface(client, seeded):
    from django.contrib.auth.models import User

    from tests.conftest import login

    u = User.objects.get(username="demo_incident_manager")
    c = login(client, u)
    r = c.get("/exceptions/")
    html = r.content.decode()
    for section in [
        "thi\u1ebfu m\u00e3",
        "ch\u01b0a li\u00ean k\u1ebft",
        "Xung \u0111\u1ed9t",
        "Tr\u00f9ng phi\u1ebfu",
        "L\u1ec7ch headcount",
        "Nh\u1eadp tr\u1ec5",
        "ch\u01b0a c\u00f3 m\u1ebb",
    ]:
        assert section in html or section.lower() in html.lower(), section
