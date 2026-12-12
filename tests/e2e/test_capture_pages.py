import pytest

from kitchentrace.core.enums import Role
from kitchentrace.operations.models import Delivery
from tests.factories import (
    DeliveryFactory,
    LocationFactory,
    LotFactory,
    MealBatchFactory,
    SampleFactory,
    SessionFactory,
    SessionMealFactory,
    SupplierFactory,
)

pytestmark = pytest.mark.e2e

CREATE_PAGES = ["/receiving/new/", "/batches/new/", "/sessions/new/", "/samples/new/"]
MIN_HEIGHT = 44

# A box of a checkbox or a radio button is small. Its label is the touch target.
CONTROL_HEIGHTS = """
() => [...document.querySelectorAll('button, input, select')]
  .filter((el) => el.type !== 'hidden' && el.getClientRects().length > 0)
  .map((el) => {
    const small = el.type === 'checkbox' || el.type === 'radio';
    const box = (small && el.closest('label') ? el.closest('label') : el).getBoundingClientRect();
    return {name: el.name || el.id || el.textContent.trim(), height: box.height};
  })
"""


@pytest.fixture
def phone(page):
    page.set_viewport_size({"width": 360, "height": 800})
    return page


@pytest.fixture
def stocked(org):
    """A supplier, a lot, a meal with a batch, and a serving place for the four create pages."""
    SupplierFactory(org=org)
    LotFactory(org=org)
    MealBatchFactory(meal__org=org)
    LocationFactory(org=org)


@pytest.mark.parametrize("path", CREATE_PAGES)
def test_capture_pages_pass_axe_at_360(
    path, live_server, phone, member, login_as, axe_scan, stocked
):
    login_as(phone, member(Role.ORG_ADMIN))
    phone.goto(f"{live_server.url}{path}")
    assert axe_scan(phone) == []


@pytest.mark.parametrize("path", CREATE_PAGES)
def test_controls_are_44_px(path, live_server, phone, member, login_as, stocked):
    login_as(phone, member(Role.ORG_ADMIN))
    phone.goto(f"{live_server.url}{path}")
    small = [c for c in phone.evaluate(CONTROL_HEIGHTS) if c["height"] < MIN_HEIGHT - 0.5]
    assert small == []


@pytest.mark.parametrize("path", CREATE_PAGES)
def test_capture_pages_have_no_sideways_scroll_at_360(
    path, live_server, phone, member, login_as, stocked
):
    login_as(phone, member(Role.ORG_ADMIN))
    phone.goto(f"{live_server.url}{path}")
    widths = phone.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
    assert widths[0] == widths[1]


def test_add_row_in_browser(live_server, phone, member, org, login_as):
    supplier = SupplierFactory(org=org)
    login_as(phone, member(Role.STOREKEEPER))
    phone.goto(f"{live_server.url}/receiving/new/")
    phone.select_option("#id_supplier", str(supplier.pk))
    assert phone.locator("#delivery-rows fieldset").count() == 5
    phone.click("#add-row")
    phone.wait_for_selector('[name="lines-5-product_name"]')
    assert phone.locator("#delivery-rows fieldset").count() == 6
    assert phone.input_value("#id_lines-TOTAL_FORMS") == "6"
    for index in range(6):
        phone.fill(f'[name="lines-{index}-product_name"]', f"Hàng {index}")
        phone.fill(f'[name="lines-{index}-qty_received"]', str(index + 1))
    phone.click("button.btn-big[type=submit]")
    phone.wait_for_url(f"{live_server.url}/receiving/")
    assert Delivery.objects.get(org=org).lines.count() == 6


def test_rejected_row_shows_its_reason_in_browser(live_server, phone, member, org, login_as):
    SupplierFactory(org=org)
    login_as(phone, member(Role.STOREKEEPER))
    phone.goto(f"{live_server.url}/receiving/new/")
    reason = phone.locator('[name="lines-0-reject_reason"]')
    assert not reason.is_visible()
    phone.check('[name="lines-0-rejected"]')
    assert reason.is_visible()


def test_batch_lot_search_enter_filters_without_submitting(
    live_server, phone, member, org, login_as
):
    from kitchentrace.operations.models import PreparationBatch

    wanted = LotFactory(org=org, external_code="LOT-CANH")
    other = LotFactory(org=org, external_code="LOT-THIT")
    login_as(phone, member(Role.KITCHEN_STAFF))
    phone.goto(f"{live_server.url}/batches/new/")
    phone.fill("#id_dish", "Canh rau")
    phone.fill("#lot-search", "LOT-CANH")
    phone.locator("#lot-search").press("Enter")
    phone.locator(f'#lot-options label[hidden] input[value="{other.pk}"]').wait_for(
        state="attached", timeout=3000
    )
    assert phone.url == f"{live_server.url}/batches/new/"
    assert not PreparationBatch.objects.filter(org=org).exists()
    assert phone.locator(f'#lot-options input[value="{wanted.pk}"]').is_visible()


@pytest.mark.parametrize("path", ["/receiving/", "/batches/", "/sessions/", "/samples/"])
def test_wide_list_scrolls_by_keyboard_at_360(
    path, live_server, phone, member, org, login_as, axe_scan
):
    meal_link = MealBatchFactory(meal__org=org, batch__org=org, batch__dish="M" * 90)
    session = SessionFactory(org=org, location=LocationFactory(org=org, name="L" * 90))
    SessionMealFactory(session=session, meal=meal_link.meal)
    SampleFactory(
        org=org,
        meal=meal_link.meal,
        batch=meal_link.batch,
        session=session,
        storage_slot="S" * 90,
    )
    DeliveryFactory(org=org, supplier__org=org, supplier__canonical_name="D" * 90)
    login_as(phone, member(Role.ORG_ADMIN))
    phone.goto(f"{live_server.url}{path}")
    assert axe_scan(phone) == []
