"""The whole flow of an incident in a browser, from a delivery to the report of the authority.

Each step uses the screen, as a user does. Only the set up and the last audit check use code.
"""

import re
from io import StringIO

import pytest
from django.core.management import call_command
from playwright.sync_api import expect

from kitchentrace.core.enums import HoldState, IncidentState, LotStatus, Role
from tests.factories import LocationFactory, SupplierFactory

pytestmark = pytest.mark.e2e

SUPPLIER = "Công ty Rau Sạch"
SITE = "Trường An Phú"
FIRST_LOT = "LOT-THIT-01"
FIRST_PRODUCT = "Thịt heo"
SECOND_PRODUCT = "Rau cải"
DISH = "Thịt kho"
MEAL = "Cơm trưa"
SUBMIT = "button.btn-big[type=submit]"


class Screen:
    """One browser page of one user. A method is one thing that a user does on a screen."""

    def __init__(self, page, base, login_as, axe_scan, make_user):
        self.page = page
        self.base = base
        self._login_as = login_as
        self._axe_scan = axe_scan
        self._make_user = make_user
        self.incident_path = ""

    def sign_in(self, role):
        self.page.context.clear_cookies()
        self._login_as(self.page, self._make_user(role))

    def open(self, path):
        self.page.goto(f"{self.base}{path}")

    def submit(self):
        self.page.click(SUBMIT)

    def clean(self):
        """The page has no serious or critical accessibility violation."""
        assert self._axe_scan(self.page) == [], self.page.url

    def incident(self, suffix=""):
        return f"{self.incident_path}{suffix}"


def record_delivery(screen):
    screen.sign_in(Role.STOREKEEPER)
    screen.open("/receiving/new/")
    page = screen.page
    page.select_option("#id_supplier", label=SUPPLIER)
    page.fill('[name="lines-0-product_name"]', FIRST_PRODUCT)
    page.fill('[name="lines-0-qty_received"]', "12")
    page.fill('[name="lines-0-lot_code"]', FIRST_LOT)
    page.fill('[name="lines-1-product_name"]', SECOND_PRODUCT)
    page.fill('[name="lines-1-qty_received"]', "5")
    screen.clean()
    screen.submit()
    page.wait_for_url(f"{screen.base}/receiving/")
    expect(page.locator("table.resp tbody")).to_contain_text(SUPPLIER)
    screen.clean()


def record_batch(screen):
    screen.sign_in(Role.KITCHEN_STAFF)
    screen.open("/batches/new/")
    page = screen.page
    page.fill("#id_dish", DISH)
    page.fill("#id_new_meal_name", MEAL)
    assert page.locator('#lot-options input[name="lots"]:checked').count() == 2
    screen.clean()
    screen.submit()
    page.wait_for_url(f"{screen.base}/batches/")
    expect(page.locator("table.resp tbody")).to_contain_text(DISH)
    screen.clean()


def record_session(screen):
    screen.sign_in(Role.SITE_MANAGER)
    screen.open("/sessions/new/")
    page = screen.page
    page.select_option("#id_location", label=SITE)
    page.fill("#id_roster_ref", "DS-01")
    page.fill("#id_headcount", "120")
    page.fill("#id_roster_count", "120")
    page.locator("#meal-choices label", has_text=MEAL).locator("input").check()
    screen.clean()
    screen.submit()
    page.wait_for_url(f"{screen.base}/sessions/")
    expect(page.locator("table.resp tbody")).to_contain_text(SITE)
    screen.clean()


def record_sample(screen):
    screen.sign_in(Role.KITCHEN_STAFF)
    screen.open("/samples/new/")
    page = screen.page
    page.select_option(
        "#id_meal", value=page.locator("#id_meal option", has_text=MEAL).get_attribute("value")
    )
    expect(page.locator("#id_batch")).not_to_have_value("")
    expect(page.locator("#id_session")).not_to_have_value("")
    page.fill("#id_storage_slot", "Tủ 1-A")
    screen.clean()
    screen.submit()
    page.wait_for_url(f"{screen.base}/samples/")
    row = page.locator("table.resp tbody tr", has_text=MEAL)
    expect(row).to_contain_text(DISH)
    expect(row).to_contain_text(SITE)
    screen.clean()


def report_incident(screen):
    screen.sign_in(Role.SITE_MANAGER)
    screen.open("/incidents/new/")
    page = screen.page
    page.fill("#id_title", "Nhiều ca đau bụng sau bữa trưa")
    page.fill("#id_case_count", "6")
    page.locator("#lot-options label", has_text=FIRST_LOT).locator("input").check()
    page.locator("#session-choices label", has_text=SITE).locator("input").check()
    meal = page.locator("#meal-choices label", has_text=MEAL).locator("input")
    meal.wait_for()
    meal.check()
    page.fill("#id_sample_status", "Còn mẫu lưu trong tủ lạnh")
    screen.clean()
    screen.submit()
    page.wait_for_url(re.compile(r"/incidents/\d+/$"))
    screen.incident_path = page.url.removeprefix(screen.base)
    expect(page.locator('[aria-current="step"]')).to_contain_text(str(IncidentState.REPORTED.label))
    screen.clean()


def open_trace(screen):
    screen.sign_in(Role.INCIDENT_MANAGER)
    screen.open(screen.incident("trace/"))
    page = screen.page
    lineage = page.locator("ol.lineage").first
    expect(lineage).to_contain_text(FIRST_LOT)
    expect(page.locator("ol.lineage li", has_text="Buổi ăn").first).to_contain_text(SITE)
    expect(page.locator("ol.lineage li", has_text="Nhóm ăn").first).to_be_visible()
    screen.clean()


def investigate_and_hold(screen):
    page = screen.page
    screen.open(screen.incident())
    page.click(
        f'form[action$="/transition/"] button:has-text("{IncidentState.UNDER_INVESTIGATION.label}")'
    )
    expect(page.locator('[aria-current="step"]')).to_contain_text(
        str(IncidentState.UNDER_INVESTIGATION.label)
    )
    screen.clean()
    page.click('a:has-text("Giữ theo phạm vi")')
    page.wait_for_url("**/holds/bulk/")
    expect(page.locator("table.resp tbody tr")).to_have_count(2)
    screen.clean()
    screen.submit()
    page.wait_for_url(f"{screen.base}{screen.incident()}")
    screen.open(screen.incident("holds/"))
    expect(page.locator("table.resp tbody tr")).to_have_count(2)
    screen.clean()
    screen.open("/incidents/new/")
    held = page.locator("#lot-options label.held", has_text=FIRST_LOT)
    expect(held).to_contain_text(str(LotStatus.HELD.label))
    screen.clean()


def close_one_hold(screen, png_file):
    screen.sign_in(Role.STOREKEEPER)
    screen.open(screen.incident("holds/"))
    page = screen.page
    row = page.locator("table.resp tbody tr").first
    row.locator('input[type="file"]').set_input_files(str(png_file))
    row.locator("form button[type=submit]").click()
    page.wait_for_url(f"{screen.base}{screen.incident('holds/')}")
    closed = page.locator("table.resp tbody tr", has_text=str(HoldState.CONFIRMED.label))
    expect(closed).to_have_count(1)
    expect(closed.locator("a", has_text="Ảnh minh chứng")).to_have_count(1)
    screen.clean()


def contain_and_notify(screen):
    screen.sign_in(Role.INCIDENT_MANAGER)
    screen.open(screen.incident())
    page = screen.page
    page.click(f'form[action$="/transition/"] button:has-text("{IncidentState.CONTAINED.label}")')
    expect(page.locator('[aria-current="step"]')).to_contain_text(
        str(IncidentState.CONTAINED.label)
    )
    screen.clean()
    screen.open(screen.incident("notify/"))
    page.locator(".audience label", has_text="Cơ quan").locator("input").check()
    page.fill("#f-why", "Nhiều ca có chung bữa ăn")
    page.fill("#f-next", "Giữ nguyên hiện trường")
    page.fill("#f-when", "Trong ngày")
    page.fill("#f-ev", "Báo cáo của điểm phục vụ")
    screen.clean()
    screen.submit()
    page.wait_for_url(f"{screen.base}{screen.incident()}")
    expect(page.locator("#notif-h + ul")).to_contain_text("SIMULATED")
    screen.clean()


def resolve(screen, png_file):
    page = screen.page
    screen.open("/evidence/new/")
    page.select_option("#f-kind", value="LAB")
    page.fill("#f-src", "Phòng xét nghiệm")
    page.fill("#f-note", "Phiếu kết quả của phòng xét nghiệm")
    page.set_input_files("#f-file", str(png_file))
    page.select_option("#id_incident", index=1)
    screen.clean()
    page.click('button:has-text("Lưu minh chứng")')
    page.wait_for_url(re.compile(r"/evidence/$"))
    screen.clean()
    screen.open(screen.incident("transition/"))
    page.select_option("#f-to", value=IncidentState.RESOLVED)
    page.fill("#f-cause", "Thịt bảo quản sai nhiệt độ")
    page.fill("#f-corr", "Sửa tủ lạnh và tập huấn nhân viên kho")
    screen.clean()
    page.click('button:has-text("Chuyển trạng thái")')
    page.wait_for_url(f"{screen.base}{screen.incident()}")
    expect(page.locator('[aria-current="step"]')).to_contain_text(str(IncidentState.RESOLVED.label))
    screen.clean()


def document(screen):
    screen.sign_in(Role.FOOD_SERVICE_MANAGER)
    screen.open(screen.incident())
    page = screen.page
    page.click(f'form[action$="/transition/"] button:has-text("{IncidentState.DOCUMENTED.label}")')
    expect(page.locator('[aria-current="step"]')).to_contain_text(
        str(IncidentState.DOCUMENTED.label)
    )
    screen.clean()
    page.click('a:has-text("Hồ sơ")')
    page.wait_for_url(f"{screen.base}{screen.incident('report/')}")
    expect(page.locator("[data-digest]")).to_have_text(re.compile(r"^[0-9a-f]{64}$"))
    screen.clean()


def read_as_authority(screen):
    screen.sign_in(Role.AUTHORITY_READONLY)
    screen.open(screen.incident("report/"))
    page = screen.page
    expect(page.locator("[data-digest]")).to_have_text(re.compile(r"^[0-9a-f]{64}$"))
    assert page.locator("main form").count() == 0
    screen.clean()
    screen.open("/audit/")
    expect(page.locator("ul.timeline li").first).to_be_visible()
    screen.clean()


@pytest.fixture
def screen(live_server, page, member, login_as, axe_scan, org):
    SupplierFactory(org=org, canonical_name=SUPPLIER)
    LocationFactory(org=org, name=SITE)
    return Screen(page, live_server.url, login_as, axe_scan, member)


def check_audit_chain():
    out = StringIO()
    call_command("verify_audit_chain", stdout=out)
    assert out.getvalue().startswith("ok")


def test_full_flow_desktop(screen, png_file):
    screen.page.set_viewport_size({"width": 1280, "height": 900})
    record_delivery(screen)
    record_batch(screen)
    record_session(screen)
    record_sample(screen)
    report_incident(screen)
    open_trace(screen)
    investigate_and_hold(screen)
    close_one_hold(screen, png_file)
    contain_and_notify(screen)
    resolve(screen, png_file)
    document(screen)
    read_as_authority(screen)
    check_audit_chain()


def test_capture_flow_phone(screen):
    screen.page.set_viewport_size({"width": 360, "height": 800})
    record_delivery(screen)
    record_batch(screen)
    record_session(screen)
    record_sample(screen)
