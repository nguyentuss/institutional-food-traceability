from typing import Any

from django import forms
from django.contrib.auth import get_user_model

from kitchentrace.accounts.models import Organization


class TenantFormMixin:
    """Limit each model choice to the rows of one organization."""

    fields: Any  # the form class that uses this mixin owns `fields`

    def __init__(self, *args: Any, org: Organization, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.org = org
        user_model = get_user_model()
        for field in self.fields.values():
            if not isinstance(field, forms.ModelChoiceField):
                continue
            if field.queryset is None:
                continue
            model: Any = field.queryset.model
            if model is user_model:
                field.queryset = model.objects.filter(membership__org=org)
            else:
                field.queryset = model.objects.for_org(org)
