import pytest
from django.apps import apps
from django.core.management import call_command
from django.core.management.color import no_style
from django.db import connection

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
    # The golden files name rows by primary key. A PostgreSQL sequence keeps counting between
    # tests, so start it again; on SQLite this does nothing.
    statements = connection.ops.sequence_reset_sql(no_style(), apps.get_models())
    with connection.cursor() as cursor:
        for statement in statements:
            cursor.execute(statement)
    call_command("seed_demo", seed=42)
    call_command("seed_incident")
    return Organization.objects.get(name="An Phát Catering")
