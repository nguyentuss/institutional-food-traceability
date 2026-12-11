import pytest

from kitchentrace.evidence.dossier import DossierBuilder
from tests.factories import EvidenceFactory, IncidentFactory


@pytest.mark.django_db
def test_dossier_digest_is_stable(seeded):
    from kitchentrace.incidents.models import Incident

    incident = Incident.objects.get(org=seeded)
    first = DossierBuilder(incident).build()
    second = DossierBuilder(incident).build()
    assert first.digest == second.digest
    assert len(first.digest) == 64
    assert first.hop_rows


@pytest.mark.django_db
def test_dossier_digest_changes_with_evidence(org):
    incident = IncidentFactory(org=org)
    before = DossierBuilder(incident).build().digest
    EvidenceFactory(org=org, incident=incident, note="Biên bản")
    after = DossierBuilder(incident).build()
    assert after.digest != before
    assert [e.note for e in after.evidence] == ["Biên bản"]
