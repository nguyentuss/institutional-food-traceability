import pytest

from kitchentrace.core.enums import Provenance
from kitchentrace.lineage.provenance import ProvenanceMachine, confirmed_fields
from kitchentrace.operations.models import ProvenanceChange
from tests.factories import MembershipFactory, SampleFactory


@pytest.mark.django_db
def test_change_writes_record(org):
    actor = MembershipFactory(org=org).user
    sample = SampleFactory(org=org, provenance=Provenance.UNCERTAIN)
    ProvenanceMachine.change(
        sample, Provenance.CONFIRMED, fields=confirmed_fields(actor, "test"), actor=actor
    )
    sample.refresh_from_db()
    assert sample.provenance == Provenance.CONFIRMED
    change = ProvenanceChange.objects.get()
    assert (change.org, change.target, change.actor) == (org, sample, actor)
    assert (change.from_state, change.to_state) == (Provenance.UNCERTAIN, Provenance.CONFIRMED)
    assert change.fields["author"] == str(actor)
    assert isinstance(change.fields["event_time"], str)
