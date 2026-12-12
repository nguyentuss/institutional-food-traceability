import re

import pytest

from kitchentrace.core.enums import IncidentState, Role
from kitchentrace.incidents.models import HoldAction, Incident
from tests.factories import (
    BatchFactory,
    BatchLotUseFactory,
    HoldFactory,
    IncidentFactory,
    LocationFactory,
    LotFactory,
    MealBatchFactory,
    NotificationFactory,
    SessionFactory,
    SessionMealFactory,
)

pytestmark = pytest.mark.e2e

MAX_TABS = 150


def tab_to(page, selector):
    """Presses Tab until the focus is on an element that matches `selector`."""
    for _ in range(MAX_TABS):
        page.keyboard.press("Tab")
        if page.evaluate("(s) => document.activeElement.matches(s)", selector):
            return
    raise AssertionError(f"Tab never reached {selector}")


@pytest.fixture
def world(org):
    """A contained incident with a lot, a batch, a meal, a session, a hold, and a notification."""
    lot = LotFactory(org=org, external_code="PORK-E2E")
    batch = BatchFactory(org=org, dish="Thịt kho")
    BatchLotUseFactory(batch=batch, lot=lot)
    link = MealBatchFactory(batch=batch, meal__org=org, meal__name="Cơm trưa")
    session = SessionFactory(org=org, location=LocationFactory(org=org, name="Điểm A"))
    SessionMealFactory(session=session, meal=link.meal)
    incident = IncidentFactory(org=org, state=IncidentState.CONTAINED, title="Sự cố thử")
    incident.suspect_lots.add(lot)
    incident.common_sessions.add(session)
    incident.common_meals.add(link.meal)
    HoldFactory(org=org, incident=incident, scope_lot=lot)
    NotificationFactory(org=org, incident=incident)
    return incident, lot


def test_incident_flow_with_keyboard_only(live_server, page, member, org, login_as):
    lot = LotFactory(org=org, external_code="PORK-KEY")
    login_as(page, member(Role.INCIDENT_MANAGER))
    page.goto(f"{live_server.url}/incidents/new/")

    tab_to(page, "#id_title")
    page.keyboard.type("Sự cố bàn phím")
    tab_to(page, f'[name="suspect_lots"][value="{lot.pk}"]')
    page.keyboard.press("Space")
    tab_to(page, "#id_common_meals_note")
    page.keyboard.type("Cơm trưa")
    tab_to(page, "#id_sample_status")
    page.keyboard.type("Còn mẫu")
    tab_to(page, "button.btn-big[type=submit]")
    page.keyboard.press("Enter")
    page.wait_for_url(re.compile(r"/incidents/\d+/$"))
    incident = Incident.objects.get(org=org)
    assert incident.state == IncidentState.REPORTED

    move = 'form[action$="/transition/"] button[type=submit]'
    tab_to(page, move)
    page.keyboard.press("Enter")
    page.wait_for_selector('[aria-current="step"]:has-text("Điều tra")')
    incident.refresh_from_db()
    assert incident.state == IncidentState.UNDER_INVESTIGATION

    tab_to(page, 'a[href$="/holds/bulk/"]')
    page.keyboard.press("Enter")
    page.wait_for_url("**/holds/bulk/")
    tab_to(page, "button.btn-big[type=submit]")
    page.keyboard.press("Enter")
    page.wait_for_url(f"**/incidents/{incident.pk}/")
    assert HoldAction.objects.filter(incident=incident).count() == 1

    tab_to(page, move)
    page.keyboard.press("Enter")
    page.wait_for_selector('[aria-current="step"]:has-text("Khoanh vùng")')
    incident.refresh_from_db()
    assert incident.state == IncidentState.CONTAINED


def test_incident_pages_pass_axe(live_server, page, member, login_as, axe_scan, world):
    incident, _ = world
    login_as(page, member(Role.ORG_ADMIN))
    pk = incident.pk
    paths = [
        "/incidents/new/",
        f"/incidents/{pk}/",
        f"/incidents/{pk}/trace/",
        f"/incidents/{pk}/holds/",
        f"/incidents/{pk}/notify/",
        f"/incidents/{pk}/report/",
    ]
    for width in (1280, 360):
        page.set_viewport_size({"width": width, "height": 900})
        for path in paths:
            page.goto(f"{live_server.url}{path}")
            assert axe_scan(page) == [], f"{path} at {width}"


def test_explorer_arrow_keys_move_focus(live_server, page, member, login_as, world):
    _, lot = world
    login_as(page, member(Role.ORG_ADMIN))
    page.goto(f"{live_server.url}/trace/?lot={lot.pk}")
    page.locator(".node.root").focus()
    assert page.evaluate("document.activeElement.dataset.col") == "0"
    page.keyboard.press("ArrowRight")
    assert page.evaluate("document.activeElement.classList.contains('node')")
    assert page.evaluate("document.activeElement.dataset.col") == "1"
    page.keyboard.press("Enter")
    selected = page.evaluate("document.activeElement.dataset.key")
    assert page.locator(f'.node.sel[data-key="{selected}"]').count() == 1
    assert page.locator("#panelbody h3").count() == 1
    page.keyboard.press("ArrowLeft")
    assert page.evaluate("document.activeElement.dataset.col") == "0"


def test_explorer_dropdowns_switch_root(live_server, page, member, login_as, world):
    incident, lot = world
    session = incident.common_sessions.get()
    meal = incident.common_meals.get()
    login_as(page, member(Role.ORG_ADMIN))
    page.goto(f"{live_server.url}/trace/")
    assert page.locator(".node.root").get_attribute("data-key") == f"lot:{lot.pk}"

    page.select_option('select[name="session"]', str(session.pk))
    page.locator(f'.node.root[data-key="session:{session.pk}"]').wait_for(timeout=3000)
    assert page.input_value('select[name="lot"]') == ""

    page.select_option('select[name="meal"]', str(meal.pk))
    page.locator(f'.node.root[data-key="meal:{meal.pk}"]').wait_for(timeout=3000)
    assert page.input_value('select[name="session"]') == ""


def test_incident_form_keeps_checked_session_across_date_and_enter_in_lot_search(
    live_server, page, member, org, login_as
):
    from datetime import timedelta

    from django.utils import timezone

    today = timezone.localdate()
    recent = SessionFactory(
        org=org, date=today - timedelta(days=1), location=LocationFactory(org=org, name="Điểm Mới")
    )
    older = SessionFactory(
        org=org, date=today - timedelta(days=9), location=LocationFactory(org=org, name="Điểm Cũ")
    )
    wanted_lot = LotFactory(org=org, external_code="LOT-TIM")
    other_lot = LotFactory(org=org, external_code="LOT-KHAC")

    login_as(page, member(Role.INCIDENT_MANAGER))
    page.goto(f"{live_server.url}/incidents/new/")
    page.fill("#id_title", "Chưa gửi vội")

    page.fill("#lot-search", "LOT-TIM")
    page.locator("#lot-search").press("Enter")
    page.locator(f'#lot-options input[value="{other_lot.pk}"]').wait_for(
        state="detached", timeout=3000
    )
    assert page.url == f"{live_server.url}/incidents/new/"
    assert not Incident.objects.filter(org=org).exists()
    assert page.locator(f'#lot-options input[value="{wanted_lot.pk}"]').is_visible()

    page.check(f'[name="common_sessions"][value="{recent.pk}"]')
    page.locator("#id_session_date").fill(older.date.isoformat())
    page.locator("#id_session_date").dispatch_event("change")
    page.locator(f'[name="common_sessions"][value="{older.pk}"]').wait_for()
    assert page.locator(f'[name="common_sessions"][value="{recent.pk}"]').is_checked()
