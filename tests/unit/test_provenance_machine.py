import pytest

from kitchentrace.core.enums import Provenance
from kitchentrace.core.errors import ProvenanceError
from kitchentrace.lineage.provenance import ProvenanceMachine

SOURCES = [None, *Provenance]
FULL_FIELDS = {
    "author": "a",
    "event_time": "t",
    "entry_time": "t",
    "artifact_ref": "r",
    "basis": "b",
    "corroborator": "c",
    "note": "n",
    "accepted_by": "u",
    "marker": "m",
    "value_a": "1",
    "value_b": "2",
    "resolution_state": "open",
    "superseded_by": "7",
}
PAIRS = [(source, target) for source in SOURCES for target in Provenance]


@pytest.mark.parametrize(("source", "target"), PAIRS)
def test_allowed_table(source, target):
    if target in ProvenanceMachine.ALLOWED[source]:
        ProvenanceMachine.require(source, target, FULL_FIELDS)
    else:
        with pytest.raises(ProvenanceError):
            ProvenanceMachine.require(source, target, FULL_FIELDS)


@pytest.mark.parametrize("target", list(Provenance))
def test_required_fields(target):
    source = next(s for s in SOURCES if target in ProvenanceMachine.ALLOWED[s])
    for name in ProvenanceMachine.REQUIRED_FIELDS[target]:
        fields = {key: value for key, value in FULL_FIELDS.items() if key != name}
        with pytest.raises(ProvenanceError, match=name):
            ProvenanceMachine.require(source, target, fields)


@pytest.mark.parametrize("target", list(Provenance))
def test_outdated_is_final(target):
    with pytest.raises(ProvenanceError):
        ProvenanceMachine.require(Provenance.OUTDATED, target, FULL_FIELDS)
