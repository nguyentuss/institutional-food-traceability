"""M3: batch/session/sample capture loop."""

import pytest

from kitchentrace.core.enums import Role
from kitchentrace.operations.models import Lot, Meal, Product, ServingLocation, Supplier


@pytest.mark.django_db
def test_batch_session_sample(org, member, client_for):
    s = Supplier.objects.create(org=org, canonical_name="S")
    p = Product.objects.create(org=org, name="P")
    lots = [
        Lot.objects.create(org=org, supplier=s, product=p, proxy_code=f"PX-{i}") for i in range(3)
    ]
    c = client_for(member(Role.KITCHEN_STAFF))
    r = c.post(
        "/batches/new/",
        {"dish": "Canh", "kitchen": "Bếp", "lot_ids": ",".join(str(lot.pk) for lot in lots)},
    )
    assert r.status_code in (302, 200)
    from kitchentrace.operations.models import PreparationBatch

    b = PreparationBatch.objects.get(org=org, dish="Canh")
    assert b.lot_uses.count() == 3
    # late back-fill -> PROBABLE at best
    r = c.post(
        "/batches/new/",
        {"dish": "Trễ", "kitchen": "B", "lot_ids": str(lots[0].pk), "entered_late": "on"},
    )
    b2 = PreparationBatch.objects.get(org=org, dish="Trễ")
    assert b2.entered_late
    assert b2.lot_uses.first().provenance == "PROBABLE"
    # session binds 2 meals + headcount mismatch flagged
    loc = ServingLocation.objects.create(org=org, name="L1")
    m1 = Meal.objects.create(org=org, name="M1")
    m2 = Meal.objects.create(org=org, name="M2")
    r = c.post(
        "/sessions/new/",
        {
            "location": loc.pk,
            "date": "2026-09-10",
            "slot": "trưa",
            "roster_ref": "R-1",
            "headcount": 800,
            "roster_count": 1000,
            "meal_ids": f"{m1.pk},{m2.pk}",
        },
    )
    from kitchentrace.operations.models import ServingSession

    sess = ServingSession.objects.get(org=org, roster_ref="R-1")
    assert sess.headcount_mismatch
    assert sess.meals.count() == 2
    # unlinked sample -> exception queue
    c.post("/samples/new/", {"meal": m1.pk, "storage_slot": "T9"})
    from kitchentrace.operations.models import RetainedSample

    assert RetainedSample.objects.filter(org=org, batch__isnull=True).exists()
