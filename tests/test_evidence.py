"""M6: lab never interpreted, dossier reproducibility + MISSING, audit append."""

import re

import pytest

from tests.conftest import login


def _without_csrf(content):
    return re.sub(rb'name="csrfmiddlewaretoken" value="[^"]+"', b"", content)


@pytest.mark.django_db
def test_dossier_reproducible_and_missing(client, seeded):
    from django.contrib.auth.models import User

    from kitchentrace.incidents.models import Incident

    inc = Incident.objects.first()
    u = User.objects.get(username="demo_food_service_manager")
    c = login(client, u)
    r1 = c.get(f"/incidents/{inc.pk}/report/")
    r2 = c.get(f"/incidents/{inc.pk}/report/")
    assert r1.status_code == 200 and _without_csrf(r1.content) == _without_csrf(r2.content)
    # seeded gaps render explicit MISSING
    assert b"MISSING" in r1.content
    # CSV edges
    r3 = c.get(f"/incidents/{inc.pk}/report/?format=csv")
    assert r3.status_code == 200 and b"provenance" in r3.content


@pytest.mark.django_db
def test_lab_not_interpreted(seeded):
    from kitchentrace.evidence.models import EvidenceItem

    # model has no verdict field by construction
    assert not any(f.name == "verdict" for f in EvidenceItem._meta.get_fields())
