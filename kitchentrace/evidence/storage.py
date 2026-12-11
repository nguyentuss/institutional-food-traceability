"""Private file storage for uploads, and the rules that an upload must pass."""

import hashlib
import os
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files import File
from django.core.files.storage import Storage, storages
from django.core.files.uploadedfile import UploadedFile
from django.db import models
from django.utils.translation import gettext_lazy as _

ALLOWED_UPLOADS = {
    ".jpg": b"\xff\xd8\xff",
    ".jpeg": b"\xff\xd8\xff",
    ".png": b"\x89PNG\r\n\x1a\n",
    ".pdf": b"%PDF-",
}

CONTENT_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".pdf": "application/pdf",
}


def private_storage() -> Storage:
    return storages["private"]


def _extension(name: str) -> str:
    return os.path.splitext(name or "")[1].lower()


def evidence_path(instance: models.Model, filename: str) -> str:
    """`<org id>/<model name>/<uuid4 hex><extension>`. The name of the user is never a part of it."""
    org_id = getattr(instance, "org_id", None)
    if org_id is None:
        org_id = instance.delivery.org_id  # type: ignore[attr-defined]  # a child row of a delivery
    return f"{org_id}/{instance._meta.model_name}/{uuid.uuid4().hex}{_extension(filename)}"


def validate_upload(file: UploadedFile) -> None:
    """Raises ValidationError for a wrong extension, wrong first bytes, or a size over the limit."""
    extension = _extension(file.name or "")
    magic = ALLOWED_UPLOADS.get(extension)
    if magic is None:
        raise ValidationError(_("Chỉ nhận tệp JPG, PNG hoặc PDF."), code="extension")
    if (file.size or 0) > settings.KT_MAX_UPLOAD_BYTES:
        limit = settings.KT_MAX_UPLOAD_BYTES // (1024 * 1024)
        raise ValidationError(f"Tệp quá lớn (tối đa {limit} MB).", code="size")
    file.seek(0)
    head = file.read(len(magic))
    file.seek(0)
    if head != magic:
        raise ValidationError(_("Nội dung tệp không khớp với đuôi tệp."), code="content")


def sha256_of(file: File) -> str:
    """SHA-256 of the whole content. Leaves the read position at the start."""
    digest = hashlib.sha256()
    file.seek(0)
    for chunk in file.chunks():
        digest.update(chunk)
    file.seek(0)
    return digest.hexdigest()
