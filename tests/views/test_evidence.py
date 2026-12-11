"""M6: lab never interpreted, dossier reproducibility + MISSING, audit append."""

import re

import pytest


def _without_csrf(content):
    return re.sub(rb'name="csrfmiddlewaretoken" value="[^"]+"', b"", content)


@pytest.mark.django_db
def test_dossier_reproducible_and_missing(client_for, seeded):
    from django.contrib.auth import get_user_model

    from kitchentrace.incidents.models import Incident

    inc = Incident.objects.first()
    u = get_user_model().objects.get(username="demo_food_service_manager")
    c = client_for(u)
    r1 = c.get(f"/incidents/{inc.pk}/report/")
    r2 = c.get(f"/incidents/{inc.pk}/report/")
    assert r1.status_code == 200
    assert _without_csrf(r1.content) == _without_csrf(r2.content)
    # seeded gaps render explicit MISSING
    assert b"MISSING" in r1.content
    # CSV edges
    r3 = c.get(f"/incidents/{inc.pk}/report/?format=csv")
    assert r3.status_code == 200
    assert b"provenance" in r3.content


@pytest.mark.django_db
def test_lab_not_interpreted(seeded):
    from kitchentrace.evidence.models import EvidenceItem

    # model has no verdict field by construction
    assert not any(f.name == "verdict" for f in EvidenceItem._meta.get_fields())


@pytest.mark.django_db
def test_report_csv_of_other_org_is_404(org, other_org, member, client_for):
    from kitchentrace.core.enums import Role
    from tests.factories import IncidentFactory

    inc = IncidentFactory(org=org)
    c = client_for(member(Role.FOOD_SERVICE_MANAGER, org=other_org))
    assert c.get(f"/incidents/{inc.pk}/report/?format=csv").status_code == 404


@pytest.mark.django_db
def test_report_csv_has_stable_header(client_for, seeded):
    from django.contrib.auth import get_user_model

    from kitchentrace.incidents.models import Incident

    inc = Incident.objects.first()
    c = client_for(get_user_model().objects.get(username="demo_food_service_manager"))
    response = c.get(f"/incidents/{inc.pk}/report/?format=csv")
    lines = response.content.decode().splitlines()
    assert lines[0] == "hop_type,id,label,provenance,basis"
    assert len(lines) > 1
