"""Batch, session, and sample capture through the views."""

import pytest

from kitchentrace.core.enums import Provenance, Role
from kitchentrace.lineage.service import TraceService
from kitchentrace.operations.models import (
    Delivery,
    Lot,
    Meal,
    PreparationBatch,
    RetainedSample,
    ServingSession,
)
from tests.factories import LocationFactory, LotFactory, MealFactory, SupplierFactory


@pytest.mark.django_db
def test_batch_session_sample(org, member, client_for):
    lots = [LotFactory(org=org) for _ in range(3)]
    c = client_for(member(Role.KITCHEN_STAFF))
    r = c.post(
        "/batches/new/",
        {"dish": "Canh", "kitchen": "Bếp", "lots": [lot.pk for lot in lots]},
    )
    assert r.status_code == 302
    assert PreparationBatch.objects.get(org=org, dish="Canh").lot_uses.count() == 3
    # a late back-fill is PROBABLE at best
    c.post(
        "/batches/new/",
        {"dish": "Trễ", "kitchen": "B", "lots": [lots[0].pk], "entered_late": "on"},
    )
    late = PreparationBatch.objects.get(org=org, dish="Trễ")
    assert late.lot_uses.get().provenance == Provenance.PROBABLE
    # a session binds two meals, and a headcount mismatch is flagged
    loc = LocationFactory(org=org)
    m1, m2 = MealFactory(org=org), MealFactory(org=org)
    c.post(
        "/sessions/new/",
        {
            "location": loc.pk,
            "date": "2026-09-10",
            "slot": "trưa",
            "roster_ref": "R-1",
            "headcount": 800,
            "roster_count": 1000,
            "meals": [m1.pk, m2.pk],
        },
    )
    session = ServingSession.objects.get(org=org, roster_ref="R-1")
    assert session.headcount_mismatch
    assert session.meals.count() == 2
    # a sample without a batch goes to the exception queue
    c.post("/samples/new/", {"meal": m1.pk, "storage_slot": "T9"})
    assert RetainedSample.objects.get(org=org).provenance == Provenance.UNCERTAIN


@pytest.mark.django_db
def test_batch_form_starts_with_the_lots_of_today_checked(org, member, client_for):
    lot = LotFactory(org=org)
    response = client_for(member(Role.KITCHEN_STAFF)).get("/batches/new/")
    assert response.context["form"]["lots"].initial == [lot.pk]


@pytest.mark.django_db
def test_batch_refuses_a_meal_and_a_new_name(org, member, client_for):
    meal = MealFactory(org=org)
    response = client_for(member(Role.KITCHEN_STAFF)).post(
        "/batches/new/", {"dish": "Canh", "kitchen": "B", "meal": meal.pk, "new_meal_name": "Khác"}
    )
    assert response.status_code == 200
    assert response.context["form"].errors["new_meal_name"]
    assert not PreparationBatch.objects.filter(org=org).exists()


@pytest.mark.django_db
def test_user_data_reaches_session_in_trace(org, member, client_for):
    supplier = SupplierFactory(org=org)
    c = client_for(member(Role.KITCHEN_STAFF))
    c.post(
        "/receiving/new/",
        {"supplier": supplier.pk, "invoice_ref": "HD-9", "lines_text": "Thịt heo,40,kg"},
    )
    lot = Lot.objects.get(org=org)
    c.post(
        "/batches/new/",
        {"dish": "Thịt kho", "kitchen": "Bếp", "lots": [lot.pk], "new_meal_name": "Cơm trưa"},
    )
    meal = Meal.objects.get(org=org, name="Cơm trưa")
    location = LocationFactory(org=org)
    c.post(
        "/sessions/new/",
        {
            "location": location.pk,
            "date": "2026-09-10",
            "slot": "trưa",
            "roster_ref": "R-9",
            "headcount": 100,
            "roster_count": 100,
            "meals": [meal.pk],
        },
    )
    assert Delivery.objects.get(org=org).lines.count() == 1
    session = ServingSession.objects.get(org=org, roster_ref="R-9")
    sessions_in_trace = set(TraceService(org).forward([lot]).exposure.session_ids)
    assert sessions_in_trace == {session.pk}


@pytest.mark.django_db
def test_batch_form_offers_no_held_lot(org, member, client_for):
    held = LotFactory(org=org, external_code="MA-DANG-GIU", status="HELD")
    free = LotFactory(org=org, external_code="MA-CON-DUNG")
    client = client_for(member(Role.KITCHEN_STAFF))
    html = client.get("/batches/new/").content.decode()
    assert free.code in html
    assert held.code not in html
    response = client.post("/batches/new/", {"dish": "Canh", "kitchen": "Bếp", "lots": [held.pk]})
    assert response.status_code == 200
    assert not PreparationBatch.objects.filter(org=org).exists()
