import pytest
from django.contrib.auth.models import User

from kitchentrace.accounts.models import Membership, Organization


@pytest.fixture
def org(db):
    return Organization.objects.create(name="Test Org")


@pytest.fixture
def users(db, org):
    out = {}
    for r in [
        "KITCHEN_STAFF",
        "STOREKEEPER",
        "SITE_MANAGER",
        "FOOD_SERVICE_MANAGER",
        "INCIDENT_MANAGER",
        "AUTHORITY_READONLY",
        "ORG_ADMIN",
    ]:
        u = User.objects.create_user(username=f"t_{r.lower()}", password="TestPass123!")
        Membership.objects.create(user=u, org=org, role=r)
        out[r] = u
    return out


@pytest.fixture
def seeded(db):
    from django.core.management import call_command

    call_command("seed_demo", seed=42)
    call_command("seed_incident")
    from kitchentrace.accounts.models import Organization

    return Organization.objects.get(name="An Phát Catering")


def login(client, user):
    client.force_login(user)
    return client
