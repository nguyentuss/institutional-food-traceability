"""The trace pages read one lineage graph."""

import re

import pytest
from django.contrib.auth import get_user_model

from kitchentrace.core.enums import Role
from kitchentrace.lineage.layout import TreeLayout
from kitchentrace.lineage.presenters import HopTable
from kitchentrace.lineage.service import TraceService
from kitchentrace.operations.models import Lot, ServingSession
from tests.factories import LotFactory


@pytest.fixture
def incident_client(client_for, seeded):
    return client_for(get_user_model().objects.get(username="demo_incident_manager"))


@pytest.mark.django_db
def test_explorer_renders_each_node_once(incident_client, seeded):
    pork = Lot.objects.get(proxy_code="LOT-HP-0610-A")
    response = incident_client.get(f"/trace/?lot={pork.pk}")
    assert response.status_code == 200
    html = response.content.decode()
    assert "<svg" in html
    assert "treedata" in html
    assert f'data-key="lot:{pork.pk}"' in html
    keys = re.findall(r'<g class="node [^"]*" transform="[^"]*" data-key="([^"]+)"', html)
    assert keys
    assert len(keys) == len(set(keys))
    assert not re.search(r"translate\(\d+,\d+,\d+\)", html)
    assert incident_client.get("/trace/").status_code == 200


@pytest.mark.django_db
def test_explorer_backward_from_session_and_meal(incident_client, seeded):
    session = ServingSession.objects.get(roster_ref="R-D1")
    response = incident_client.get(f"/trace/?session={session.pk}")
    assert response.status_code == 200
    assert f'data-key="session:{session.pk}"' in response.content.decode()
    meal = session.meals.first()
    assert incident_client.get(f"/trace/?meal={meal.pk}").status_code == 200


@pytest.mark.django_db
def test_explorer_uses_at_most_20_queries(incident_client, seeded, django_assert_max_num_queries):
    pork = Lot.objects.get(proxy_code="LOT-HP-0610-A")
    with django_assert_max_num_queries(20):
        assert incident_client.get(f"/trace/?lot={pork.pk}").status_code == 200


@pytest.mark.django_db
def test_forward_page_of_other_org_is_404(org, other_org, member, client_for):
    lot = LotFactory(org=org)
    client = client_for(member(Role.INCIDENT_MANAGER, org=other_org))
    assert client.get(f"/trace/forward/{lot.pk}/").status_code == 404


@pytest.mark.django_db
def test_layout_keeps_the_keys_of_the_explorer_script(seeded):
    pork = Lot.objects.get(proxy_code="LOT-HP-0610-A")
    tree = TreeLayout(TraceService(seeded).forward([pork])).compute()
    assert tree["root"] == f"lot:{pork.pk}"
    assert {"nodes", "edges", "width", "height", "root"} <= tree.keys()
    types = {n["type"] for n in tree["nodes"]}
    assert {"lot", "batch", "meal", "session", "group"} <= types
    keys = {n["key"] for n in tree["nodes"]}
    assert len(keys) == len(tree["nodes"])
    for node in tree["nodes"]:
        assert {"key", "type", "label", "sub", "provenance", "basis", "detail", "x", "y"} <= (
            node.keys()
        )
    by_key = {n["key"]: n for n in tree["nodes"]}
    for edge in tree["edges"]:
        assert edge["fkey"] in keys
        assert edge["tkey"] in keys
        assert by_key[edge["tkey"]]["x"] > by_key[edge["fkey"]]["x"]
    for item in tree["nodes"] + tree["edges"]:
        assert all(isinstance(v, int) for k, v in item.items() if k in {"x", "y", "mx", "my"})
    assert tree["width"] > 400
    assert tree["height"] > 60


@pytest.mark.django_db
def test_layout_backward_shows_missing_lot_and_supplier(seeded):
    session = ServingSession.objects.get(roster_ref="R-D1")
    tree = TreeLayout(TraceService(seeded).backward(sessions=[session])).compute()
    assert tree["root"] == f"session:{session.pk}"
    assert any(n["type"] == "supplier" for n in tree["nodes"])
    assert any(n["type"] == "lot" and n["provenance"] == "MISSING" for n in tree["nodes"])


@pytest.mark.django_db
def test_layout_of_an_empty_trace_is_a_blank_canvas(org):
    tree = TreeLayout(TraceService(org).forward([])).compute()
    assert tree["nodes"] == []
    assert tree["root"] == ""


@pytest.mark.django_db
def test_explorer_has_table_view(incident_client, seeded):
    pork = Lot.objects.get(proxy_code="LOT-HP-0610-A")
    html = incident_client.get(f"/trace/?lot={pork.pk}").content.decode()
    rows = HopTable(TraceService(seeded).forward([pork])).rows()
    table = html[html.index('id="hop-table"') :]
    body = table[table.index("<tbody") : table.index("</tbody>")]
    assert body.count("<tr") == len(rows)
    assert rows[0].label in body


@pytest.mark.django_db
def test_explorer_nodes_are_focus_stops_with_a_column(incident_client, seeded):
    pork = Lot.objects.get(proxy_code="LOT-HP-0610-A")
    html = incident_client.get(f"/trace/?lot={pork.pk}").content.decode()
    nodes = re.findall(r'<g class="node [^"]*"[^>]*>', html)
    assert nodes
    assert all('tabindex="0"' in n and "data-col=" in n and "data-row=" in n for n in nodes)
    assert 'aria-live="polite"' in html
