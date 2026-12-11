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
