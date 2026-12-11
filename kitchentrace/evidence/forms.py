from django import forms

from kitchentrace.core.enums import EvidenceKind
from kitchentrace.core.forms import TenantFormMixin
from kitchentrace.evidence.models import EvidenceItem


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
        ]
        labels = {
            "kind": "Loại",
            "source": "Nguồn",
            "note": "Ghi chú (vì sao mục này quan trọng)",
            "file": "Tệp đính kèm",
            "incident": "Vụ việc",
            "delivery": "Phiếu giao",
            "batch": "Mẻ chế biến",
            "sample": "Mẫu lưu",
            "hold": "Lệnh giữ",
        }
        widgets = {
            "kind": forms.Select(attrs={"id": "f-kind"}),
            "source": forms.TextInput(
                attrs={"id": "f-src", "placeholder": "VD: kho, line 1, trạm y tế"}
            ),
            "note": forms.TextInput(attrs={"id": "f-note"}),
            "file": forms.ClearableFileInput(attrs={"id": "f-file"}),
        }

    def __init__(self, *args, org, **kwargs):
        super().__init__(*args, org=org, **kwargs)
        self.instance.org = org
        self.fields["kind"].choices = EvidenceKind.choices
        self.fields["kind"].initial = EvidenceKind.NOTE
        self.fields["source"].required = False
