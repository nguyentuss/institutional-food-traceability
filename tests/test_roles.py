"""M1: auth, cross-org isolation, readonly-has-no-POST."""

import pytest
from django.contrib.auth.models import User

from kitchentrace.accounts.models import Membership, Organization
from tests.conftest import login

POST_ROUTES = [
    "/receiving/new/",
    "/batches/new/",
    "/sessions/new/",
    "/samples/new/",
    "/incidents/new/",
    "/evidence/new/",
]


@pytest.mark.django_db
def test_authorized_and_unauthorized(client, org, users):
    c = login(client, users["KITCHEN_STAFF"])
    assert c.get("/receiving/").status_code == 200
    client.logout()
    r = client.get("/receiving/")
    assert r.status_code in (302, 403)


@pytest.mark.django_db
def test_cross_org_isolation(client, org, users):
    from kitchentrace.operations.models import Supplier

    other = Organization.objects.create(name="Other")
    u2 = User.objects.create_user(username="other", password="xY123456!")
    Membership.objects.create(user=u2, org=other, role="KITCHEN_STAFF")
    Supplier.objects.create(org=org, canonical_name="Mine")
    c = login(client, u2)
    # other org user must not see first org supplier in form queryset nor list
    r = c.get("/receiving/")
    assert r.status_code == 200
    assert b"Mine" not in r.content


@pytest.mark.django_db
def test_readonly_has_no_post(client, org, users):
    from kitchentrace.operations.models import Delivery

    c = login(client, users["AUTHORITY_READONLY"])
    assert c.get("/evidence/").status_code == 200
    assert c.get("/incidents/1/report/").status_code in (200, 404)
    n0 = Delivery.objects.count()
    for url in POST_ROUTES:
        r = c.post(url, {})
        assert r.status_code == 403, url
    assert Delivery.objects.count() == n0


@pytest.mark.django_db
def test_kitchen_sees_no_admin_links(client, org, users):
    c = login(client, users["KITCHEN_STAFF"])
    for url in ["/receiving/", "/batches/", "/sessions/"]:
        r = c.get(url)
        assert b"/admin" not in r.content
        assert b"authority" not in r.content.lower() or b"read" not in r.content.lower()
