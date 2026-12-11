"""The eight main pages of the application, for the page size test and the browser tests."""

from django.contrib.auth import get_user_model
from django.urls import reverse

from kitchentrace.incidents.models import Incident
from kitchentrace.operations.models import Lot

PAGE_NAMES = (
    "home",
    "receiving",
    "receiving_new",
    "exceptions",
    "trace",
    "incident_detail",
    "incident_holds",
    "incident_report",
)


def main_page_urls(org) -> dict[str, str]:
    """Maps the page name to its URL, for the seeded demo organization."""
    lot = Lot.objects.get(org=org, proxy_code="LOT-HP-0610-A")
    incident = Incident.objects.get(org=org)
    return {
        "home": reverse("home"),
        "receiving": reverse("receiving"),
        "receiving_new": reverse("receiving_new"),
        "exceptions": reverse("exceptions"),
        "trace": f"{reverse('trace_explorer')}?lot={lot.pk}",
        "incident_detail": reverse("incident_detail", kwargs={"pk": incident.pk}),
        "incident_holds": reverse("incident_holds", kwargs={"pk": incident.pk}),
        "incident_report": reverse("incident_report", kwargs={"pk": incident.pk}),
    }


def manager_user():
    """A demo user whose role sees all eight pages and needs no second factor."""
    return get_user_model().objects.get(username="demo_org_admin")
