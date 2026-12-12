"""M6: lab never interpreted, dossier reproducibility + MISSING, audit append."""

import hashlib
import re

import pytest
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from kitchentrace.core.enums import EvidenceKind, Provenance, Role
from kitchentrace.evidence.models import EvidenceItem
from kitchentrace.evidence.storage import ALLOWED_UPLOADS
from tests.factories import (
    DeliveryFactory,
    DeliveryLineFactory,
    EvidenceFactory,
    HoldFactory,
    IncidentFactory,
)

PNG = ALLOWED_UPLOADS[".png"] + b"image-body"


def _without_csrf(content):
    content = re.sub(rb'name="csrfmiddlewaretoken" value="[^"]+"', b"", content)
    return re.sub(rb'"X-CSRFToken": "[^"]+"', b"", content)


@pytest.mark.django_db
def test_dossier_reproducible_and_missing(client_for, seeded):
    from django.contrib.auth import get_user_model

    from kitchentrace.incidents.models import Incident

    inc = Incident.objects.first()
    u = get_user_model().objects.get(username="demo_food_service_manager")
    c = client_for(u)
    r1 = c.get(f"/incidents/{inc.pk}/report/")
    r2 = c.get(f"/incidents/{inc.pk}/report/")
    assert r1.status_code == 200
    assert _without_csrf(r1.content) == _without_csrf(r2.content)
    # seeded gaps render explicit MISSING
    assert b"MISSING" in r1.content
    # CSV edges
    r3 = c.get(f"/incidents/{inc.pk}/report/?format=csv")
    assert r3.status_code == 200
    assert b"provenance" in r3.content
    digest = r3["X-Dossier-Digest"]
    assert len(digest) == 64
    assert digest in r1.content.decode()
    assert digest in r2.content.decode()


@pytest.mark.django_db
def test_lab_not_interpreted(seeded):
    from kitchentrace.evidence.models import EvidenceItem

    # model has no verdict field by construction
    assert not any(f.name == "verdict" for f in EvidenceItem._meta.get_fields())


@pytest.mark.django_db
def test_report_csv_of_other_org_is_404(org, other_org, member, client_for):
    from kitchentrace.core.enums import Role
    from tests.factories import IncidentFactory

    inc = IncidentFactory(org=org)
    c = client_for(member(Role.FOOD_SERVICE_MANAGER, org=other_org))
    assert c.get(f"/incidents/{inc.pk}/report/?format=csv").status_code == 404


@pytest.mark.django_db
def test_report_csv_has_stable_header(client_for, seeded):
    from django.contrib.auth import get_user_model

    from kitchentrace.incidents.models import Incident

    inc = Incident.objects.first()
    c = client_for(get_user_model().objects.get(username="demo_food_service_manager"))
    response = c.get(f"/incidents/{inc.pk}/report/?format=csv")
    lines = response.content.decode().splitlines()
    assert lines[0] == "hop_type,id,label,provenance,basis"
    assert len(lines) > 1


@pytest.fixture
def files(org):
    """One stored file of each of the three kinds, all in `org`."""
    incident = IncidentFactory(org=org)
    item = EvidenceFactory(org=org, incident=incident)
    item.file.save("a.png", ContentFile(PNG))
    hold = HoldFactory(org=org, incident=incident)
    hold.evidence_file.save("b.png", ContentFile(PNG))
    line = DeliveryLineFactory(delivery=DeliveryFactory(org=org))
    line.photo.save("c.png", ContentFile(PNG))
    return {
        "evidence": reverse("evidence_file", kwargs={"pk": item.pk}),
        "hold": reverse("hold_file", kwargs={"pk": incident.pk, "hid": hold.pk}),
        "line": reverse("delivery_line_photo", kwargs={"pk": line.pk}),
    }


@pytest.mark.django_db
def test_evidence_upload_stores_name_and_hash(org, member, client_for):
    client = client_for(member(Role.INCIDENT_MANAGER))
    upload = SimpleUploadedFile("Phiếu giao.png", PNG, content_type="image/png")
    response = client.post(
        reverse("evidence_new"), {"kind": EvidenceKind.PHOTO, "note": "x", "file": upload}
    )
    assert response.status_code == 302
    item = EvidenceItem.objects.get(org=org)
    assert item.file_name == "Phiếu giao.png"
    assert item.file_sha256 == hashlib.sha256(PNG).hexdigest()
    assert "Phi" not in item.file.name


@pytest.mark.django_db
def test_evidence_upload_refuses_html(org, member, client_for):
    client = client_for(member(Role.INCIDENT_MANAGER))
    upload = SimpleUploadedFile("note.html", b"<html></html>", content_type="text/html")
    response = client.post(
        reverse("evidence_new"), {"kind": EvidenceKind.NOTE, "note": "x", "file": upload}
    )
    assert response.status_code == 200
    assert response.context["form"].errors["file"]
    assert not EvidenceItem.objects.filter(org=org).exists()


@pytest.mark.django_db
def test_evidence_form_needs_file_or_note(org, member, client_for):
    from kitchentrace.incidents.guards import LabEvidenceAttached

    incident = IncidentFactory(org=org)
    response = client_for(member(Role.INCIDENT_MANAGER)).post(
        reverse("evidence_new"),
        {"kind": EvidenceKind.LAB, "incident": incident.pk, "note": "   "},
    )
    assert response.status_code == 200
    assert response.context["form"].non_field_errors()
    assert not EvidenceItem.objects.filter(org=org).exists()
    assert LabEvidenceAttached().unmet(incident)


@pytest.mark.django_db
@pytest.mark.parametrize("kind", ["evidence", "hold", "line"])
def test_file_view_serves_own_org(kind, files, member, client_for):
    response = client_for(member(Role.INCIDENT_MANAGER)).get(files[kind])
    assert response.status_code == 200
    assert response["Content-Type"] == "image/png"
    assert response["X-Content-Type-Options"] == "nosniff"
    assert b"".join(response.streaming_content) == PNG


@pytest.mark.django_db
@pytest.mark.parametrize("kind", ["evidence", "hold", "line"])
def test_file_view_of_other_org_is_404(kind, files, other_org, member, client_for):
    client = client_for(member(Role.ORG_ADMIN, org=other_org))
    assert client.get(files[kind]).status_code == 404


@pytest.mark.django_db
@pytest.mark.parametrize("kind", ["evidence", "hold", "line"])
def test_file_view_needs_login(kind, files, client):
    response = client.get(files[kind])
    assert response.status_code == 302
    assert response["Location"].startswith(reverse("login"))


@pytest.mark.django_db
def test_media_url_is_gone(settings, member, client_for):
    settings.DEBUG = True
    assert client_for(member(Role.ORG_ADMIN)).get("/media/x.png").status_code == 404


@pytest.mark.django_db
def test_superseded_evidence_is_outdated(org, member, client_for):
    old = EvidenceFactory(org=org)
    client = client_for(member(Role.INCIDENT_MANAGER))
    form_page = client.get(reverse("evidence_new")).content.decode()
    assert "EvidenceItem object" not in form_page
    assert f'<option value="{old.pk}">{old.get_kind_display()} #{old.pk}' in form_page
    response = client.post(
        reverse("evidence_new"),
        {"kind": EvidenceKind.NOTE, "note": "mới", "supersedes": old.pk},
    )
    assert response.status_code == 302
    old.refresh_from_db()
    assert old.provenance == Provenance.OUTDATED
    page = client.get(reverse("evidence_list")).content.decode()
    assert "mới" in page
    assert "Ghi chú" in page
    again = client.post(
        reverse("evidence_new"),
        {"kind": EvidenceKind.NOTE, "note": "lần nữa", "supersedes": old.pk},
    )
    assert again.status_code == 200
    assert again.context["form"].errors["supersedes"]


SECTIONS = [
    "1. Tóm tắt",
    "2. Phạm vi",
    "3. Truy vết xuôi/ngược",
    "4. Chưa giải quyết",
    "5. Minh chứng",
    "6. Hành động giữ hàng",
    "7. Thông báo",
    "8. Dòng thời gian",
    "9. Giải quyết",
]


@pytest.mark.django_db
def test_report_shows_each_section(org, member, client_for):
    incident = IncidentFactory(org=org)
    html = (
        client_for(member(Role.INCIDENT_MANAGER))
        .get(reverse("incident_report", kwargs={"pk": incident.pk}))
        .content.decode()
    )
    titles = re.findall(r"<h2[^>]*>([^<]+)</h2>", html)
    assert titles == SECTIONS
    assert "Chưa có lệnh giữ nào." in html
    assert "Chưa có thông báo nào." in html
