from typing import Any

from django import forms
from django.utils.translation import gettext_lazy as _

from kitchentrace.accounts.models import Organization
from kitchentrace.core.enums import EvidenceKind, Provenance
from kitchentrace.core.errors import ProvenanceError
from kitchentrace.core.forms import TenantFormMixin
from kitchentrace.evidence.models import EvidenceItem
from kitchentrace.evidence.storage import sha256_of, validate_upload
from kitchentrace.lineage.provenance import ProvenanceMachine


class EvidenceForm(TenantFormMixin, forms.ModelForm):
    class Meta:
        model = EvidenceItem
        fields = [
            "kind",
            "source",
            "note",
            "file",
            "incident",
            "delivery",
            "batch",
            "sample",
            "hold",
            "supersedes",
        ]
        labels = {
            "kind": _("Loại"),
            "source": _("Nguồn"),
            "note": _("Ghi chú (vì sao mục này quan trọng)"),
            "file": _("Tệp đính kèm"),
            "incident": _("Vụ việc"),
            "delivery": _("Phiếu giao"),
            "batch": _("Mẻ chế biến"),
            "sample": _("Mẫu lưu"),
            "hold": _("Lệnh giữ"),
            "supersedes": _("Thay thế mục cũ"),
        }
        help_texts = {
            "supersedes": _("Mục cũ sẽ chuyển sang trạng thái Cũ. Cả hai mục vẫn được giữ.")
        }
        widgets = {
            "kind": forms.Select(attrs={"id": "f-kind"}),
            "source": forms.TextInput(
                attrs={"id": "f-src", "placeholder": _("VD: kho, line 1, trạm y tế")}
            ),
            "note": forms.TextInput(attrs={"id": "f-note"}),
            "file": forms.ClearableFileInput(attrs={"id": "f-file"}),
        }

    def __init__(self, *args: Any, org: Organization, **kwargs: Any) -> None:
        super().__init__(*args, org=org, **kwargs)
        self.instance.org = org
        self.fields["kind"].choices = EvidenceKind.choices
        self.fields["kind"].initial = EvidenceKind.NOTE
        self.fields["source"].required = False
        self.fields["file"].validators.append(validate_upload)
        self.fields["incident"].queryset = self.fields["incident"].queryset.order_by("-reported_at")
        self.fields["delivery"].queryset = (
            self.fields["delivery"].queryset.select_related("supplier").order_by("-received_at")
        )
        self.fields["batch"].queryset = self.fields["batch"].queryset.order_by("-started_at")
        self.fields["sample"].queryset = (
            self.fields["sample"].queryset.select_related("meal").order_by("-taken_at")
        )
        self.fields["hold"].queryset = (
            self.fields["hold"]
            .queryset.select_related("scope_lot", "scope_batch", "scope_meal")
            .order_by("-created_at")
        )
        self.fields["supersedes"].queryset = self.fields["supersedes"].queryset.order_by(
            "-timestamp"
        )

    def clean(self) -> dict[str, Any]:
        data = super().clean() or {}
        if not (data.get("file") or "file" in self.errors or (data.get("note") or "").strip()):
            raise forms.ValidationError("Cần đính kèm tệp hoặc ghi chú minh chứng.")
        return data

    def clean_supersedes(self) -> Any:
        old = self.cleaned_data["supersedes"]
        if old is not None:
            try:
                ProvenanceMachine.require(
                    old.provenance, Provenance.OUTDATED, {"superseded_by": "new"}
                )
            except ProvenanceError as error:
                raise forms.ValidationError(str(error)) from error
        return old

    def save(self, commit: bool = True) -> EvidenceItem:
        upload = self.cleaned_data.get("file")
        if upload and hasattr(upload, "chunks"):
            self.instance.file_name = upload.name[:255]
            self.instance.file_sha256 = sha256_of(upload)
        return super().save(commit=commit)
