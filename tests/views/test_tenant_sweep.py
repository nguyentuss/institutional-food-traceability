import pytest
from django.urls import reverse

from kitchentrace.core.enums import Role
from kitchentrace.operations.models import RetainedSample
from tests.factories import (
    BatchFactory,
    DeliveryFactory,
    DeliveryLineFactory,
    HoldFactory,
    IncidentFactory,
    LocationFactory,
    LotFactory,
    MealFactory,
    MembershipFactory,
    SampleFactory,
    SessionFactory,
    SupplierFactory,
)
from tests.views.routes import ROUTES

WITH_OBJECT = [r for r in ROUTES if r.kwargs]
CREATE_PAGES = [r for r in ROUTES if r.permission and r.permission.is_write and not r.post_only]
FOREIGN = "ZZ-Foreign"


def _id(route):
    return route.name


@pytest.fixture
def foreign_rows(other_org):
    """One row of each kind in `other_org`, with a name that no page of `org` can hold."""
    supplier = SupplierFactory(org=other_org, canonical_name=f"{FOREIGN}-supplier")
    delivery = DeliveryFactory(org=other_org, supplier=supplier, invoice_ref=f"{FOREIGN}-invoice")
    DeliveryLineFactory(delivery=delivery)
    lot = LotFactory(org=other_org, supplier=supplier, external_code=f"{FOREIGN}-lot")
    meal = MealFactory(org=other_org, name=f"{FOREIGN}-meal")
    SampleFactory(org=other_org, meal=meal)
    BatchFactory(org=other_org, dish=f"{FOREIGN}-dish")
    SessionFactory(org=other_org, location=LocationFactory(org=other_org, name=f"{FOREIGN}-place"))
    incident = IncidentFactory(org=other_org, title=f"{FOREIGN}-incident")
    HoldFactory(org=other_org, incident=incident, scope_lot=lot)
    MembershipFactory(org=other_org, user__username=f"{FOREIGN}-user", role=Role.STOREKEEPER)
    return lot


@pytest.mark.django_db
@pytest.mark.parametrize("route", WITH_OBJECT, ids=_id)
def test_object_of_other_org_is_404(route, other_org, member, client_for, route_objects):
    client = client_for(member(Role.ORG_ADMIN, org=other_org))
    url = route.url(route_objects)
    response = client.post(url, {}) if route.post_only else client.get(url)
    assert response.status_code == 404


@pytest.mark.django_db
@pytest.mark.parametrize("route", CREATE_PAGES, ids=_id)
def test_form_choices_hold_own_rows_only(route, member, client_for, route_objects, foreign_rows):
    response = client_for(member(Role.ORG_ADMIN)).get(route.url(route_objects))
    assert response.status_code == 200
    assert FOREIGN not in response.content.decode()


@pytest.mark.django_db
def test_post_with_foreign_id_creates_nothing(org, other_org, member, client_for):
    meal = MealFactory(org=other_org)
    response = client_for(member(Role.KITCHEN_STAFF)).post(
        "/samples/new/", {"meal": meal.pk, "storage_slot": "T1"}
    )
    assert response.status_code == 200
    assert response.context["form"].errors["meal"]
    assert not RetainedSample.objects.filter(org=org).exists()


@pytest.mark.django_db
def test_lot_options_hold_own_org_only(org, member, client_for, foreign_rows):
    mine = LotFactory(org=org)
    client = client_for(member(Role.KITCHEN_STAFF))
    for name, key in (("batch_lot_options", "lots"), ("incident_lot_options", "suspect_lots")):
        for params in ({}, {"q": FOREIGN}, {"q": "ZZ", key: [foreign_rows.pk]}):
            html = client.get(reverse(name), params).content.decode()
            assert FOREIGN not in html
        assert mine.code in client.get(reverse(name)).content.decode()
