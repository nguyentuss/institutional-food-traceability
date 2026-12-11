import pytest
from django.urls import reverse

from kitchentrace.core.enums import IncidentState, Role
from kitchentrace.incidents.presenters import NextStep
from tests.factories import IncidentFactory


def _links(incident, role):
    return {
        status.target: {link.requirement.code: link for link in links}
        for status, links in NextStep(incident, role).targets()
    }


@pytest.mark.django_db
def test_next_step_links_each_requirement(org):
    incident = IncidentFactory(org=org, state=IncidentState.UNDER_INVESTIGATION)
    links = _links(incident, Role.INCIDENT_MANAGER)
    assert links[IncidentState.CONTAINED]["has_hold"].url == reverse(
        "hold_bulk_new", kwargs={"pk": incident.pk}
    )
    contained = IncidentFactory(org=org, state=IncidentState.CONTAINED)
    cause = _links(contained, Role.INCIDENT_MANAGER)[IncidentState.RESOLVED]
    assert cause["cause"].url.startswith(
        reverse("incident_transition", kwargs={"pk": contained.pk})
    )
    assert "focus=cause" in cause["cause"].url
    evidence = cause["lab_evidence"].url
    assert evidence.startswith(reverse("evidence_new"))
    assert "incident=" in evidence


@pytest.mark.django_db
def test_next_step_links_notification_and_evidence(org):
    incident = IncidentFactory(
        org=org, state=IncidentState.RESOLVED, cause="x", corrective_list="y"
    )
    codes = _links(incident, Role.INCIDENT_MANAGER)[IncidentState.DOCUMENTED]
    assert codes["has_notification"].url == reverse("incident_notify", kwargs={"pk": incident.pk})
    assert f"incident={incident.pk}" in codes["has_evidence"].url


@pytest.mark.django_db
def test_next_step_has_no_link_for_a_page_the_role_cannot_open(org):
    incident = IncidentFactory(org=org, state=IncidentState.UNDER_INVESTIGATION)
    link = _links(incident, Role.SITE_MANAGER)[IncidentState.CONTAINED]["has_hold"]
    assert link.url is None
    assert link.label


@pytest.mark.django_db
def test_next_step_has_no_link_for_a_field_with_no_page(org):
    incident = IncidentFactory(org=org, case_count=0)
    link = _links(incident, Role.INCIDENT_MANAGER)[IncidentState.UNDER_INVESTIGATION]["case_count"]
    assert link.url is None


@pytest.mark.django_db
def test_next_step_reports_who_can_act(org):
    incident = IncidentFactory(org=org, state=IncidentState.UNDER_INVESTIGATION)
    assert NextStep(incident, Role.INCIDENT_MANAGER).can_transition
    assert not NextStep(incident, Role.SITE_MANAGER).can_transition
