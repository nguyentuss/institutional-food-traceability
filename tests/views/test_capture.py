"""Batch, session, and sample capture through the views."""

from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from kitchentrace.core.enums import DeliveryState, Provenance, Role
from kitchentrace.evidence.storage import ALLOWED_UPLOADS
from kitchentrace.lineage.service import TraceService
from kitchentrace.operations.models import (
    Delivery,
    DeliveryLine,
    Lot,
    Meal,
    PreparationBatch,
    RetainedSample,
    ServingSession,
)
from kitchentrace.operations.queries import ExceptionQueue
from tests.factories import (
    BatchFactory,
    DeliveryFactory,
    LocationFactory,
    LotFactory,
    MealBatchFactory,
    MealFactory,
    ProductFactory,
    SampleFactory,
    SessionFactory,
    SessionMealFactory,
    SupplierFactory,
)
from tests.views.delivery_post import delivery_data


@pytest.mark.django_db
def test_batch_then_session_then_sample_are_recorded(org, member, client_for):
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
        delivery_data(
            supplier, [{"product_name": "Thịt heo", "qty_received": "40"}], invoice_ref="HD-9"
        ),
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
def test_batch_form_refuses_a_held_lot(org, member, client_for):
    held = LotFactory(org=org, external_code="MA-DANG-GIU", status="HELD")
    LotFactory(org=org, external_code="MA-CON-DUNG")
    client = client_for(member(Role.KITCHEN_STAFF))
    response = client.post("/batches/new/", {"dish": "Canh", "kitchen": "Bếp", "lots": [held.pk]})
    assert response.status_code == 200
    assert not PreparationBatch.objects.filter(org=org).exists()


@pytest.mark.django_db
def test_batch_form_hides_and_refuses_a_discarded_lot(org, member, client_for):
    discarded = LotFactory(org=org, external_code="MA-DA-HUY", status="DISCARDED")
    active = LotFactory(org=org, external_code="MA-CON-DUNG")
    client = client_for(member(Role.KITCHEN_STAFF))
    page = client.get("/batches/new/")
    assert page.context["form"]["lots"].initial == [active.pk]
    assert discarded.code not in page.content.decode()
    assert discarded.code not in client.get(reverse("batch_lot_options")).content.decode()
    response = client.post(
        "/batches/new/", {"dish": "Canh", "kitchen": "Bếp", "lots": [discarded.pk]}
    )
    assert response.status_code == 200
    assert response.context["form"].errors["lots"]
    assert not PreparationBatch.objects.filter(org=org).exists()


def _post_delivery(client, supplier, rows, **kwargs):
    return client.post("/receiving/new/", delivery_data(supplier, rows, **kwargs))


@pytest.mark.django_db
def test_empty_rows_are_ignored(org, member, client_for):
    supplier = SupplierFactory(org=org)
    rows = [
        {"product_name": "Rau", "qty_received": "10"},
        {"unit": "hộp"},
        {"product_name": "Cải", "qty_received": "5"},
        {"reject_reason": "ghi nhầm rồi bỏ chọn"},
        {"product_name": "Gạo", "qty_received": "20", "lot_code": "NCC-1"},
    ]
    response = _post_delivery(client_for(member(Role.KITCHEN_STAFF)), supplier, rows)
    assert response.status_code == 302
    assert Delivery.objects.get(org=org).lines.count() == 3


@pytest.mark.django_db
def test_delivery_needs_one_row(org, member, client_for):
    supplier = SupplierFactory(org=org)
    response = _post_delivery(client_for(member(Role.KITCHEN_STAFF)), supplier, [])
    assert response.status_code == 200
    assert response.context["formset"].non_form_errors()
    assert not Delivery.objects.filter(org=org).exists()


@pytest.mark.django_db
def test_rejected_row_needs_reason(org, member, client_for):
    supplier = SupplierFactory(org=org)
    client = client_for(member(Role.KITCHEN_STAFF))
    row = {"product_name": "Cá", "qty_received": "3", "rejected": "on"}
    response = _post_delivery(client, supplier, [row])
    assert response.status_code == 200
    assert response.context["formset"].errors[0]["reject_reason"]
    assert not Delivery.objects.filter(org=org).exists()
    response = _post_delivery(client, supplier, [{**row, "reject_reason": "ôi"}])
    assert response.status_code == 302
    line = DeliveryLine.objects.get(delivery__org=org)
    assert (line.rejected, line.reject_reason, line.lot) == (True, "ôi", None)


@pytest.mark.django_db
def test_row_view_returns_row_and_total(org, member, client_for):
    response = client_for(member(Role.KITCHEN_STAFF)).get(reverse("receiving_row"), {"index": 5})
    assert response.status_code == 200
    html = response.content.decode()
    assert 'name="lines-5-product_name"' in html
    assert 'name="lines-TOTAL_FORMS"' in html
    assert 'value="6"' in html
    assert "hx-swap-oob" in html


@pytest.mark.django_db
@pytest.mark.parametrize("index", ["x", "-1", "50"])
def test_row_view_refuses_a_bad_index(index, member, client_for):
    response = client_for(member(Role.KITCHEN_STAFF)).get(
        reverse("receiving_row"), {"index": index}
    )
    assert response.status_code == 400


@pytest.mark.django_db
def test_invoiced_quantity_opens_conflict(org, member, client_for):
    supplier = SupplierFactory(org=org)
    row = {"product_name": "Thịt", "qty_received": "40", "qty_invoiced": "45"}
    _post_delivery(client_for(member(Role.KITCHEN_STAFF)), supplier, [row])
    line = DeliveryLine.objects.get(delivery__org=org)
    assert list(ExceptionQueue(org).open_conflicts()) == [line]


@pytest.mark.django_db
def test_delivery_row_keeps_a_photo(org, member, client_for):
    supplier = SupplierFactory(org=org)
    photo = SimpleUploadedFile("a.png", ALLOWED_UPLOADS[".png"] + b"x", "image/png")
    row = {"product_name": "Thịt", "qty_received": "4", "photo": photo}
    response = _post_delivery(client_for(member(Role.KITCHEN_STAFF)), supplier, [row])
    assert response.status_code == 302
    assert DeliveryLine.objects.get(delivery__org=org).photo


@pytest.mark.django_db
def test_delivery_row_refuses_a_bad_photo(org, member, client_for):
    supplier = SupplierFactory(org=org)
    photo = SimpleUploadedFile("a.html", b"<html></html>", "text/html")
    row = {"product_name": "Thịt", "qty_received": "4", "photo": photo}
    response = _post_delivery(client_for(member(Role.KITCHEN_STAFF)), supplier, [row])
    assert response.status_code == 200
    assert response.context["formset"].errors[0]["photo"]


@pytest.mark.django_db
def test_duplicate_delivery_warns_with_a_link_to_resolve(org, member, client_for):
    supplier = SupplierFactory(org=org)
    rows = [{"product_name": "Gạo", "qty_received": "10"}]
    client = client_for(member(Role.STOREKEEPER))
    _post_delivery(client, supplier, rows)
    response = _post_delivery(client, supplier, rows, invoice_ref="HD-2")
    duplicate = Delivery.objects.get(org=org, state=DeliveryState.DUPLICATE_FLAGGED)
    page = client.get(response["Location"]).content.decode()
    assert reverse("exception_duplicate", kwargs={"pk": duplicate.pk}) in page


@pytest.mark.django_db
def test_duplicate_warning_has_no_link_without_the_permission(org, member, client_for):
    supplier = SupplierFactory(org=org)
    rows = [{"product_name": "Gạo", "qty_received": "10"}]
    client = client_for(member(Role.KITCHEN_STAFF))
    _post_delivery(client, supplier, rows)
    response = _post_delivery(client, supplier, rows, invoice_ref="HD-2")
    page = client.get(response["Location"]).content.decode()
    assert "/exceptions/deliveries/" not in page
    assert "Cảnh báo trùng" in page


@pytest.fixture
def lot_days_ago(org):
    def make(days, **kwargs):
        lot = LotFactory(org=org, **kwargs)
        Lot.objects.filter(pk=lot.pk).update(created_at=timezone.now() - timedelta(days=days))
        return lot

    return make


def _checked(html, lot):
    """True if the checkbox of `lot` is in the page and has the attribute `checked`."""
    for tag in html.split("<input")[1:]:
        tag = tag.split(">")[0]
        if f'value="{lot.pk}"' in tag and 'name="lots"' in tag:
            return " checked" in tag
    raise AssertionError(f"no checkbox for lot {lot.pk}")


@pytest.mark.django_db
def test_batch_form_preselects_lots_of_today(org, member, client_for, lot_days_ago):
    today, old = lot_days_ago(0), lot_days_ago(2)
    html = client_for(member(Role.KITCHEN_STAFF)).get("/batches/new/").content.decode()
    assert _checked(html, today)
    assert not _checked(html, old)


@pytest.mark.django_db
def test_batch_form_lists_only_the_last_three_days(org, member, client_for, lot_days_ago):
    lot = lot_days_ago(5, external_code="CU-RICH")
    html = client_for(member(Role.KITCHEN_STAFF)).get("/batches/new/").content.decode()
    assert lot.code not in html


@pytest.mark.django_db
def test_lot_options_search(org, member, client_for):
    meat = LotFactory(org=org, product=ProductFactory(org=org, name="Thịt bò"))
    fish = LotFactory(org=org, product=ProductFactory(org=org, name="Cá basa"))
    response = client_for(member(Role.KITCHEN_STAFF)).get(reverse("batch_lot_options"), {"q": "bò"})
    assert response.status_code == 200
    html = response.content.decode()
    assert meat.code in html
    assert fish.code not in html


@pytest.mark.django_db
def test_lot_options_search_matches_code_and_supplier(org, member, client_for):
    by_code = LotFactory(org=org, external_code="ZED-1")
    by_supplier = LotFactory(
        org=org, supplier=SupplierFactory(org=org, canonical_name="Hợp tác Xanh")
    )
    other = LotFactory(org=org)
    client = client_for(member(Role.KITCHEN_STAFF))
    html = client.get(reverse("batch_lot_options"), {"q": "zed"}).content.decode()
    assert by_code.code in html
    assert other.code not in html
    html = client.get(reverse("batch_lot_options"), {"q": "Xanh"}).content.decode()
    assert by_supplier.code in html
    assert other.code not in html


@pytest.mark.django_db
def test_lot_options_keep_the_selected_lots(org, member, client_for):
    chosen = LotFactory(org=org, product=ProductFactory(org=org, name="Rau"))
    LotFactory(org=org, product=ProductFactory(org=org, name="Cá"))
    response = client_for(member(Role.KITCHEN_STAFF)).get(
        reverse("batch_lot_options"), {"q": "Cá", "lots": [chosen.pk, "x"]}
    )
    assert _checked(response.content.decode(), chosen)


def _row(html, lot):
    """The `<label>` of one lot in the options partial."""
    return next(r for r in html.split("<label")[1:] if f'value="{lot.pk}"' in r)


@pytest.mark.django_db
def test_lot_options_hide_selected_lots_that_do_not_match_the_search(org, member, client_for):
    chosen = LotFactory(org=org, product=ProductFactory(org=org, name="Rau"))
    match = LotFactory(org=org, product=ProductFactory(org=org, name="Cá"))
    response = client_for(member(Role.KITCHEN_STAFF)).get(
        reverse("batch_lot_options"), {"q": "Cá", "lots": [chosen.pk]}
    )
    html = response.content.decode()
    assert _checked(html, chosen)  # the choice is kept so that it is still posted
    assert "hidden" in _row(html, chosen).split(">")[0]  # but it is not shown
    assert "hidden" not in _row(html, match).split(">")[0]


@pytest.mark.django_db
def test_incident_lot_options_hide_selected_lots_that_do_not_match(org, member, client_for):
    chosen = LotFactory(org=org, product=ProductFactory(org=org, name="Rau"))
    LotFactory(org=org, product=ProductFactory(org=org, name="Cá"))
    response = client_for(member(Role.INCIDENT_MANAGER)).get(
        reverse("incident_lot_options"), {"q": "Cá", "suspect_lots": [chosen.pk]}
    )
    html = response.content.decode()
    assert " checked" in _row(html, chosen)
    assert "hidden" in _row(html, chosen).split(">")[0]


@pytest.mark.django_db
def test_lot_options_show_held_lot_disabled(org, member, client_for):
    held = LotFactory(org=org, status="HELD")
    html = client_for(member(Role.KITCHEN_STAFF)).get(reverse("batch_lot_options")).content.decode()
    tag = next(t.split(">")[0] for t in html.split("<input")[1:] if f'value="{held.pk}"' in t)
    assert "disabled" in tag


@pytest.mark.django_db
def test_session_form_lists_meals_of_the_date_with_dishes(org, member, client_for):
    meal_batch = MealBatchFactory(meal__org=org, meal__name="Cơm trưa", batch__dish="Canh chua")
    other = MealFactory(org=org, name="Bữa cũ", date=timezone.localdate() - timedelta(days=3))
    client = client_for(member(Role.KITCHEN_STAFF))
    html = client.get("/sessions/new/").content.decode()
    assert "Cơm trưa" in html
    assert "Canh chua" in html
    assert other.name not in html
    day = other.date.isoformat()
    assert other.name in client.get("/sessions/new/", {"date": day}).content.decode()
    assert meal_batch.meal.name not in client.get("/sessions/new/", {"date": day}).content.decode()


@pytest.mark.django_db
def test_session_mismatch_warns_with_a_link_to_the_correction(org, member, client_for):
    location = LocationFactory(org=org)
    client = client_for(member(Role.STOREKEEPER))
    response = client.post(
        "/sessions/new/",
        {
            "location": location.pk,
            "date": "2026-09-10",
            "slot": "trưa",
            "headcount": 800,
            "roster_count": 1000,
        },
    )
    session = ServingSession.objects.get(org=org)
    page = client.get(response["Location"]).content.decode()
    assert reverse("exception_session_counts", kwargs={"pk": session.pk}) in page


@pytest.mark.django_db
def test_sample_form_follows_meal(org, member, client_for):
    meal = MealFactory(org=org)
    mine = MealBatchFactory(meal=meal, batch__dish="Mẻ của món")
    BatchFactory(org=org, dish="Mẻ khác")
    SessionMealFactory(session=SessionFactory(org=org), meal=meal)
    SessionMealFactory(session=SessionFactory(org=org), meal=meal)
    response = client_for(member(Role.KITCHEN_STAFF)).get("/samples/new/", {"meal": meal.pk})
    form = response.context["form"]
    assert list(form.fields["batch"].queryset) == [mine.batch]
    assert form.fields["session"].queryset.count() == 2
    assert "Mẻ khác" not in response.content.decode()
    assert (form["batch"].value(), form["session"].value()) == (None, None)


@pytest.mark.django_db
def test_sample_form_selects_the_only_batch_and_session(org, member, client_for):
    meal = MealFactory(org=org)
    batch = MealBatchFactory(meal=meal).batch
    session = SessionMealFactory(session=SessionFactory(org=org), meal=meal).session
    response = client_for(member(Role.KITCHEN_STAFF)).get("/samples/new/", {"meal": meal.pk})
    form = response.context["form"]
    assert (form["batch"].value(), form["session"].value()) == (batch.pk, session.pk)


@pytest.mark.django_db
def test_sample_post_refuses_a_batch_of_another_meal(org, member, client_for):
    meal = MealFactory(org=org)
    stranger = BatchFactory(org=org)
    response = client_for(member(Role.KITCHEN_STAFF)).post(
        "/samples/new/", {"meal": meal.pk, "batch": stranger.pk}
    )
    assert response.status_code == 200
    assert response.context["form"].errors["batch"]


@pytest.mark.django_db
def test_sample_form_ignores_a_bad_meal_parameter(org, member, client_for):
    client = client_for(member(Role.KITCHEN_STAFF))
    assert client.get("/samples/new/", {"meal": "abc"}).status_code == 200
    assert client.get("/samples/new/", {"meal": "999999"}).status_code == 200


@pytest.mark.django_db
def test_list_search_and_pages_keep_query(org, member, client_for, monkeypatch):
    from kitchentrace.operations import views

    monkeypatch.setattr(views.DeliveryListView, "paginate_by", 2)
    mine = SupplierFactory(org=org, canonical_name="Hợp tác Xanh")
    other = SupplierFactory(org=org, canonical_name="Công ty Đỏ")
    for number in range(3):
        DeliveryFactory(org=org, supplier=mine, invoice_ref=f"A-{number}")
    DeliveryFactory(org=org, supplier=other, invoice_ref="B-0")
    client = client_for(member(Role.KITCHEN_STAFF))
    response = client.get("/receiving/", {"q": "Xanh"})
    html = response.content.decode()
    assert "Công ty Đỏ" not in html
    assert "q=Xanh&amp;page=2" in html
    assert len(response.context["deliveries"]) == 2
    assert "Công ty Đỏ" in client.get("/receiving/", {"q": "B-0"}).content.decode()


@pytest.mark.django_db
def test_lists_filter_by_date_and_name(org, member, client_for):
    client = client_for(member(Role.KITCHEN_STAFF))
    today = timezone.localdate().isoformat()
    old = DeliveryFactory(org=org, supplier__org=org)
    Delivery.objects.filter(pk=old.pk).update(received_at=timezone.now() - timedelta(days=9))
    BatchFactory(org=org, dish="Canh khoai")
    BatchFactory(org=org, dish="Thịt kho")
    SessionFactory(org=org, location=LocationFactory(org=org, name="Căn tin A"))
    SessionFactory(org=org, location=LocationFactory(org=org, name="Căn tin B"))
    SessionMealFactory(session=SessionFactory(org=org), meal=MealFactory(org=org))
    SampleFactory(org=org, meal=MealFactory(org=org, name="Cơm gà"))
    SampleFactory(org=org, meal=MealFactory(org=org, name="Cháo"))
    assert len(client.get("/receiving/", {"date": today}).context["deliveries"]) == 0
    assert len(client.get("/receiving/").context["deliveries"]) == 1
    assert len(client.get("/batches/", {"q": "khoai"}).context["batches"]) == 1
    assert len(client.get("/sessions/", {"q": "tin A"}).context["sessions"]) == 1
    assert len(client.get("/samples/", {"q": "gà"}).context["samples"]) == 1
    assert len(client.get("/samples/", {"date": "2001-01-01"}).context["samples"]) == 0
    assert client.get("/samples/", {"date": "not-a-date"}).status_code == 200
