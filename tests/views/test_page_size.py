import pytest
from django.test import Client

from tests.views.main_pages import PAGE_NAMES, main_page_urls, manager_user

# HTML bytes of each main page on the commit before PR-14, for the user `demo_org_admin`.
BASELINE_BYTES = {
    "home": 16954,
    "receiving": 17662,
    "receiving_new": 15099,
    "exceptions": 20001,
    "trace": 64619,
    "incident_detail": 16756,
    "incident_holds": 14188,
    "incident_report": 27436,
}


@pytest.mark.parametrize("page", PAGE_NAMES)
def test_html_size_does_not_grow(seeded, page):
    client = Client()
    client.force_login(manager_user())
    response = client.get(main_page_urls(seeded)[page])
    assert response.status_code == 200
    assert len(response.content) <= BASELINE_BYTES[page]
