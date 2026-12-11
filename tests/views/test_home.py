import pytest

from kitchentrace.core.enums import Role
from kitchentrace.core.policy import POLICY, Permission
from tests.factories import BatchFactory, DeliveryFactory, IncidentFactory, MealFactory

CAPTURE = "home_capture.html"
OVERSIGHT = "home_oversight.html"
CAPTURE_CREATE = (
    Permission.RECEIVING_CREATE,
    Permission.BATCH_CREATE,
    Permission.SESSION_CREATE,
    Permission.SAMPLE_CREATE,
)


def _expected(role):
    allowed = POLICY.permissions_for(role)
    if Permission.INCIDENT_TRANSITION in allowed:
        return OVERSIGHT
    return CAPTURE if allowed.intersection(CAPTURE_CREATE) else OVERSIGHT


@pytest.mark.django_db
@pytest.mark.parametrize("role", list(Role))
def test_home_variant_by_permission(role, member, client_for):
    response = client_for(member(role)).get("/")
    names = [t.name for t in response.templates]
    assert (CAPTURE in names) == (_expected(role) == CAPTURE)
    assert (OVERSIGHT in names) == (_expected(role) == OVERSIGHT)


@pytest.mark.django_db
def test_known_roles_get_the_named_variant(member, client_for):
    kitchen = [t.name for t in client_for(member(Role.KITCHEN_STAFF)).get("/").templates]
    readonly = [t.name for t in client_for(member(Role.AUTHORITY_READONLY)).get("/").templates]
    assert CAPTURE in kitchen
    assert OVERSIGHT in readonly


@pytest.mark.django_db
def test_capture_home_shows_actions_counts_and_own_records(org, member, client_for):
    user = member(Role.STOREKEEPER)
    DeliveryFactory(org=org)
    BatchFactory(org=org)
    client = client_for(user)
    client.post("/samples/new/", {"meal": MealFactory(org=org).pk})
    response = client.get("/")
    context = response.context
    assert context["today_deliveries"] == 1
    assert context["today_batches"] == 1
    assert len(context["own_records"]) == 1
    html = response.content.decode()
    for name in ("receiving_new", "batch_new", "session_new", "sample_new"):
        assert f'data-action="{name}"' in html


@pytest.mark.django_db
def test_capture_home_lists_only_own_records(org, member, client_for):
    mine, theirs = member(Role.STOREKEEPER), member(Role.STOREKEEPER)
    meal = MealFactory(org=org)
    client_for(theirs).post("/samples/new/", {"meal": meal.pk})
    response = client_for(mine).get("/")
    assert len(response.context["own_records"]) == 0


@pytest.mark.django_db
def test_oversight_home_shows_incidents_holds_and_audit(org, member, client_for):
    IncidentFactory(org=org, title="Sự cố nặng")
    response = client_for(member(Role.INCIDENT_MANAGER)).get("/")
    html = response.content.decode()
    assert "Sự cố nặng" in html
    assert "exc_total" in response.context
    assert response.context["recent"] is not None
