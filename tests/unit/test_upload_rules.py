import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile

from kitchentrace.evidence.storage import ALLOWED_UPLOADS, evidence_path, validate_upload

PNG = ALLOWED_UPLOADS[".png"] + b"rest"
JPEG = ALLOWED_UPLOADS[".jpg"] + b"rest"
PDF = ALLOWED_UPLOADS[".pdf"] + b"1.7"


def test_upload_refuses_html():
    with pytest.raises(ValidationError):
        validate_upload(SimpleUploadedFile("x.html", b"<html></html>"))


def test_upload_refuses_wrong_first_bytes():
    with pytest.raises(ValidationError):
        validate_upload(SimpleUploadedFile("x.png", b"<html><script>1</script></html>"))


def test_upload_refuses_large_file(settings):
    settings.KT_MAX_UPLOAD_BYTES = 10 * 1024 * 1024
    big = SimpleUploadedFile("x.pdf", PDF + b"0" * (11 * 1024 * 1024))
    with pytest.raises(ValidationError):
        validate_upload(big)


@pytest.mark.parametrize(("name", "content"), [("a.png", PNG), ("a.JPG", JPEG), ("a.pdf", PDF)])
def test_upload_accepts_png_jpeg_pdf(name, content):
    upload = SimpleUploadedFile(name, content)
    validate_upload(upload)
    assert upload.read() == content


class _Row:
    org_id = 4

    class _meta:
        model_name = "evidenceitem"


def test_evidence_path_is_random():
    first = evidence_path(_Row(), "secret-name.PNG")
    second = evidence_path(_Row(), "secret-name.PNG")
    assert first != second
    assert "secret-name" not in first + second
    org_id, model, leaf = first.split("/")
    assert (org_id, model) == ("4", "evidenceitem")
    assert len(leaf) == 32 + len(".png")
    assert leaf.endswith(".png")
