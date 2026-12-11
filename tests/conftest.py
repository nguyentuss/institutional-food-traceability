import pytest
from django.core.management import call_command

from kitchentrace.accounts.models import Organization
from tests.factories import MembershipFactory, OrganizationFactory, UserFactory


@pytest.fixture
def org(db):
    return OrganizationFactory(name="Test Org")


@pytest.fixture
def other_org(db):
    return OrganizationFactory(name="Other Org")


@pytest.fixture
def member(db, org):
    """Returns make(role, org=org) -> User with a membership."""

    def make(role, org=org):
        user = UserFactory()
        MembershipFactory(user=user, org=org, role=role)
        return user

    return make


@pytest.fixture
def client_for(client):
    """Returns login(user) -> a test client with that user."""

    def login(user):
        client.force_login(user)
        return client

    return login


@pytest.fixture
def seeded(db):
    call_command("seed_demo", seed=42)
    call_command("seed_incident")
    return Organization.objects.get(name="An Phát Catering")
