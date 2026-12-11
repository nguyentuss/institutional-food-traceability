"""M3: batch/session/sample capture loop."""

import pytest

from operations.models import Lot, Meal, Product, ServingLocation, Supplier
from tests.conftest import login


@pytest.mark.django_db
def test_batch_session_sample(client, org, users):
    s = Supplier.objects.create(org=org, canonical_name="S")
    p = Product.objects.create(org=org, name="P")
    lots = [
        Lot.objects.create(org=org, supplier=s, product=p, proxy_code=f"PX-{i}") for i in range(3)
    ]
    c = login(client, users["KITCHEN_STAFF"])
    r = c.post(
        "/batches/new/",
        {"dish": "Canh", "kitchen": "B\u1ebfp", "lot_ids": ",".join(str(lot.pk) for lot in lots)},
    )
    assert r.status_code in (302, 200)
    from operations.models import PreparationBatch

    b = PreparationBatch.objects.get(org=org, dish="Canh")
    assert b.lot_uses.count() == 3
    # late back-fill -> PROBABLE at best
    r = c.post(
        "/batches/new/",
        {"dish": "Tr\u1ec5", "kitchen": "B", "lot_ids": str(lots[0].pk), "entered_late": "on"},
    )
    b2 = PreparationBatch.objects.get(org=org, dish="Tr\u1ec5")
    assert b2.entered_late and b2.lot_uses.first().provenance == "PROBABLE"
    # session binds 2 meals + headcount mismatch flagged
    loc = ServingLocation.objects.create(org=org, name="L1")
    m1 = Meal.objects.create(org=org, name="M1")
    m2 = Meal.objects.create(org=org, name="M2")
    r = c.post(
        "/sessions/new/",
        {
            "location": loc.pk,
            "date": "2026-09-10",
            "slot": "tr\u01b0a",
            "roster_ref": "R-1",
            "headcount": 800,
            "roster_count": 1000,
            "meal_ids": f"{m1.pk},{m2.pk}",
        },
    )
    from operations.models import ServingSession

    sess = ServingSession.objects.get(org=org, roster_ref="R-1")
    assert sess.headcount_mismatch and sess.meals.count() == 2
    # unlinked sample -> exception queue
    c.post("/samples/new/", {"meal": m1.pk, "storage_slot": "T9"})
    from operations.models import RetainedSample

    assert RetainedSample.objects.filter(org=org, batch__isnull=True).exists()
