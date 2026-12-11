import pytest
from django import forms
from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction

from kitchentrace.accounts.models import Membership
from kitchentrace.core.forms import TenantFormMixin
from kitchentrace.core.models import TenantModel
from kitchentrace.operations.models import BatchLotUse, DeliveryLine, Lot, Supplier
from tests.factories import (
    BatchLotUseFactory,
    DeliveryLineFactory,
    LotFactory,
    MembershipFactory,
    SupplierFactory,
    UserFactory,
)

APP_LABELS = ["accounts", "operations", "incidents", "evidence"]
SKIPPED = {"Organization", "User", "Membership"}


def test_user_model_is_custom():
    assert get_user_model()._meta.label == "accounts.User"


def test_second_membership_raises(org, other_org):
    user = UserFactory()
    MembershipFactory(user=user, org=org)
    with pytest.raises(IntegrityError), transaction.atomic():
        Membership.objects.create(user=user, org=other_org, role="KITCHEN_STAFF")


def test_for_org_returns_own_rows(org, other_org):
    mine = LotFactory(org=org)
    LotFactory(org=other_org)
    assert list(Lot.objects.for_org(org)) == [mine]


def test_child_queryset_for_org(org, other_org):
    mine = DeliveryLineFactory(delivery__org=org)
    DeliveryLineFactory(delivery__org=other_org)
    assert list(DeliveryLine.objects.for_org(org)) == [mine]


def test_each_model_has_a_tenant_rule():
    missing = []
    for label in APP_LABELS:
        for model in apps.get_app_config(label).get_models():
            if model.__name__ in SKIPPED:
                continue
            if not (issubclass(model, TenantModel) or hasattr(model.objects, "for_org")):
                missing.append(model.__name__)
    assert missing == []


def test_tenant_form_scopes_choices(org, other_org):
    mine = SupplierFactory(org=org)
    SupplierFactory(org=other_org)
    member = MembershipFactory(org=org).user
    MembershipFactory(org=other_org)

    class PickForm(TenantFormMixin, forms.Form):
        supplier = forms.ModelChoiceField(Supplier.objects.all())
        keeper = forms.ModelChoiceField(get_user_model().objects.all())

    form = PickForm(org=org)
    assert list(form.fields["supplier"].queryset) == [mine]
    assert list(form.fields["keeper"].queryset) == [member]


def test_factories_keep_one_org(db):
    lot = LotFactory()
    assert lot.supplier.org == lot.org
    assert lot.product.org == lot.org
    use = BatchLotUseFactory()
    assert use.lot.org == use.batch.org
    assert BatchLotUse.objects.for_org(use.batch.org).count() == 1
