from django import forms
from django.contrib.auth import get_user_model


class TenantFormMixin:
    """Limit each model choice to the rows of one organization."""

    def __init__(self, *args, org, **kwargs):
        super().__init__(*args, **kwargs)
        self.org = org
        user_model = get_user_model()
        for field in self.fields.values():
            if not isinstance(field, forms.ModelChoiceField):
                continue
            model = field.queryset.model
            if model is user_model:
                field.queryset = model.objects.filter(membership__org=org)
            else:
                field.queryset = model.objects.for_org(org)
