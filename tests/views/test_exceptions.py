import pytest
from django.urls import reverse

from kitchentrace.core.enums import DeliveryState, Provenance, Role
from kitchentrace.operations.models import RetainedSample
from tests.factories import (
    BatchFactory,
    DeliveryFactory,
    DeliveryLineFactory,
    LotFactory,
    MealFactory,
    SampleFactory,
    SessionFactory,
)


@pytest.fixture
def store_client(org, member, client_for):
    return client_for(member(Role.STOREKEEPER))


@pytest.mark.django_db
def test_illegal_change_is_a_form_error(org, store_client):
    sample = SampleFactory(org=org, provenance=Provenance.UNCERTAIN)
    batch, session = BatchFactory(org=org), SessionFactory(org=org)
    url = reverse("exception_sample_link", kwargs={"pk": sample.pk})
    data = {"batch": batch.pk, "session": session.pk}
    assert store_client.post(url, data).status_code == 302
    response = store_client.post(url, data)
    assert response.status_code == 200
    assert response.context["form"].non_field_errors()
    assert RetainedSample.objects.get(pk=sample.pk).provenance == Provenance.CONFIRMED


@pytest.mark.django_db
def test_exception_page_uses_at_most_12_queries(
    seeded, member, client_for, django_assert_max_num_queries
):
    client = client_for(member(Role.STOREKEEPER, org=seeded))
    with django_assert_max_num_queries(12):
        response = client.get(reverse("exceptions"))
    assert response.status_code == 200


@pytest.mark.django_db
def test_each_item_has_an_action_link(org, store_client):
    lot = LotFactory(org=org, external_code=None, proxy_code="P-1")
    sample = SampleFactory(org=org, provenance=Provenance.UNCERTAIN)
    line = DeliveryLineFactory(delivery=DeliveryFactory(org=org), qty_invoiced=99)
    dupe = DeliveryFactory(org=org, state=DeliveryState.DUPLICATE_FLAGGED)
    session = SessionFactory(org=org, headcount=100, roster_count=60)
    meal = MealFactory(org=org)
    page = store_client.get(reverse("exceptions")).content.decode()
    for name, obj in [
        ("exception_lot_code", lot),
        ("exception_sample_link", sample),
        ("exception_line_settle", line),
        ("exception_duplicate", dupe),
        ("exception_session_counts", session),
        ("exception_meal_batches", meal),
    ]:
        assert reverse(name, kwargs={"pk": obj.pk}) in page


@pytest.mark.django_db
def test_lot_code_page_sets_code_and_redirects(org, store_client):
    lot = LotFactory(org=org, external_code=None, proxy_code="P-1")
    url = reverse("exception_lot_code", kwargs={"pk": lot.pk})
    response = store_client.post(url, {"external_code": "NCC-1"})
    assert (response.status_code, response["Location"]) == (302, reverse("exceptions"))
    lot.refresh_from_db()
    assert lot.external_code == "NCC-1"


@pytest.mark.django_db
def test_duplicate_page_merges_and_refuses_used_lot(org, store_client):
    delivery = DeliveryFactory(
        org=org, state=DeliveryState.DUPLICATE_FLAGGED, duplicate_of=DeliveryFactory(org=org)
    )
    url = reverse("exception_duplicate", kwargs={"pk": delivery.pk})
    assert store_client.post(url, {"action": "dismiss", "note": "Hai chuyến"}).status_code == 302
    delivery.refresh_from_db()
    assert delivery.state == DeliveryState.DUPLICATE_DISMISSED
    again = store_client.post(url, {"action": "merge", "note": "x"})
    assert again.status_code == 200
    assert again.context["form"].non_field_errors()
