import statistics
import time

import pytest

from kitchentrace.core.enums import Role
from tests.factories import SupplierFactory
from tests.views.delivery_post import delivery_data

LIMIT_MS = 500


@pytest.mark.django_db
def test_delivery_post_is_fast(org, member, client_for):
    supplier = SupplierFactory(org=org)
    client = client_for(member(Role.KITCHEN_STAFF))
    times = []
    for number in range(5):
        rows = [
            {"product_name": f"Hàng {number}-{row}", "qty_received": str(row + 1)}
            for row in range(5)
        ]
        started = time.perf_counter()
        response = client.post("/receiving/new/", delivery_data(supplier, rows))
        times.append((time.perf_counter() - started) * 1000)
        assert response.status_code == 302
    assert statistics.median(times) < LIMIT_MS


@pytest.mark.django_db
@pytest.mark.parametrize("state", ["REPORTED", "CONTAINED", "RESOLVED"])
def test_workspace_uses_at_most_15_queries(
    state, seeded, client_for, django_assert_max_num_queries
):
    from django.contrib.auth import get_user_model

    from kitchentrace.incidents.models import Incident

    incident = Incident.objects.get(org=seeded, title__startswith="INC-0610-01")
    Incident.objects.filter(pk=incident.pk).update(state=state)
    manager = get_user_model().objects.get(username="demo_incident_manager")
    client = client_for(manager)
    with django_assert_max_num_queries(15):
        assert client.get(f"/incidents/{incident.pk}/").status_code == 200


@pytest.mark.django_db
def test_evidence_form_and_oversight_home_avoid_n_plus_one(
    org, member, client_for, django_assert_max_num_queries
):
    from datetime import timedelta

    from django.utils import timezone

    from tests.factories import (
        BatchFactory,
        DeliveryFactory,
        EvidenceFactory,
        HoldFactory,
        IncidentFactory,
        LotFactory,
        MealFactory,
        SampleFactory,
    )

    incident = IncidentFactory(org=org)
    past = timezone.now() - timedelta(hours=2)
    for _ in range(10):
        DeliveryFactory(org=org, supplier=SupplierFactory(org=org))
        meal = MealFactory(org=org)
        batch = BatchFactory(org=org)
        lot = LotFactory(org=org)
        SampleFactory(org=org, meal=meal, batch=batch)
        EvidenceFactory(org=org, incident=incident)
        HoldFactory(org=org, incident=incident, scope_lot=lot, deadline=past)
        HoldFactory(org=org, incident=incident, scope_lot=None, scope_batch=batch, deadline=past)
        HoldFactory(org=org, incident=incident, scope_lot=None, scope_meal=meal, deadline=past)

    client = client_for(member(Role.INCIDENT_MANAGER))
    with django_assert_max_num_queries(12):
        assert client.get("/evidence/new/").status_code == 200
    with django_assert_max_num_queries(16):
        response = client.get("/")
        assert response.status_code == 200
        assert f"/incidents/{incident.pk}/holds/" in response.content.decode()
