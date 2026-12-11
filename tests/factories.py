"""One factory for each model. A child object takes its organization from its parent."""

from decimal import Decimal

import factory
from django.contrib.auth import get_user_model
from factory.django import DjangoModelFactory

from kitchentrace.accounts.models import Membership, Organization
from kitchentrace.core.enums import Audience, EvidenceKind, IncidentState, Role
from kitchentrace.evidence.models import EvidenceItem
from kitchentrace.incidents.models import HoldAction, Incident, Notification
from kitchentrace.operations.models import (
    BatchLotUse,
    Delivery,
    DeliveryLine,
    Lot,
    Meal,
    MealBatch,
    PreparationBatch,
    Product,
    RetainedSample,
    ServingLocation,
    ServingSession,
    SessionMeal,
    Supplier,
)

PASSWORD = "TestPass123!"


def same_org(path):
    return factory.SelfAttribute(path)


class OrganizationFactory(DjangoModelFactory):
    class Meta:
        model = Organization

    name = factory.Sequence(lambda n: f"Org {n}")


class UserFactory(DjangoModelFactory):
    class Meta:
        model = get_user_model()
        skip_postgeneration_save = True

    username = factory.Sequence(lambda n: f"user_{n}")

    @factory.post_generation
    def password(self, create, extracted, **kwargs):
        self.set_password(extracted or PASSWORD)
        if create:
            self.save()


class MembershipFactory(DjangoModelFactory):
    class Meta:
        model = Membership

    user = factory.SubFactory(UserFactory)
    org = factory.SubFactory(OrganizationFactory)
    role = Role.KITCHEN_STAFF


class SupplierFactory(DjangoModelFactory):
    class Meta:
        model = Supplier

    org = factory.SubFactory(OrganizationFactory)
    canonical_name = factory.Sequence(lambda n: f"NCC {n}")


class ProductFactory(DjangoModelFactory):
    class Meta:
        model = Product

    org = factory.SubFactory(OrganizationFactory)
    name = factory.Sequence(lambda n: f"Món hàng {n}")


class LotFactory(DjangoModelFactory):
    class Meta:
        model = Lot

    org = factory.SubFactory(OrganizationFactory)
    supplier = factory.SubFactory(SupplierFactory, org=same_org("..org"))
    product = factory.SubFactory(ProductFactory, org=same_org("..org"))
    external_code = factory.Sequence(lambda n: f"EXT-{n:04d}")


class DeliveryFactory(DjangoModelFactory):
    class Meta:
        model = Delivery

    org = factory.SubFactory(OrganizationFactory)
    supplier = factory.SubFactory(SupplierFactory, org=same_org("..org"))
    invoice_ref = factory.Sequence(lambda n: f"HD-{n:04d}")


class DeliveryLineFactory(DjangoModelFactory):
    class Meta:
        model = DeliveryLine

    delivery = factory.SubFactory(DeliveryFactory)
    product = factory.SubFactory(ProductFactory, org=same_org("..delivery.org"))
    lot = factory.SubFactory(LotFactory, org=same_org("..delivery.org"))
    qty_received = Decimal("10")


class BatchFactory(DjangoModelFactory):
    class Meta:
        model = PreparationBatch

    org = factory.SubFactory(OrganizationFactory)
    dish = factory.Sequence(lambda n: f"Món {n}")


class BatchLotUseFactory(DjangoModelFactory):
    class Meta:
        model = BatchLotUse

    batch = factory.SubFactory(BatchFactory)
    lot = factory.SubFactory(LotFactory, org=same_org("..batch.org"))


class MealFactory(DjangoModelFactory):
    class Meta:
        model = Meal

    org = factory.SubFactory(OrganizationFactory)
    name = factory.Sequence(lambda n: f"Bữa {n}")


class MealBatchFactory(DjangoModelFactory):
    class Meta:
        model = MealBatch

    meal = factory.SubFactory(MealFactory)
    batch = factory.SubFactory(BatchFactory, org=same_org("..meal.org"))


class LocationFactory(DjangoModelFactory):
    class Meta:
        model = ServingLocation

    org = factory.SubFactory(OrganizationFactory)
    name = factory.Sequence(lambda n: f"Điểm {n}")


class SessionFactory(DjangoModelFactory):
    class Meta:
        model = ServingSession

    org = factory.SubFactory(OrganizationFactory)
    location = factory.SubFactory(LocationFactory, org=same_org("..org"))


class SessionMealFactory(DjangoModelFactory):
    class Meta:
        model = SessionMeal

    session = factory.SubFactory(SessionFactory)
    meal = factory.SubFactory(MealFactory, org=same_org("..session.org"))


class SampleFactory(DjangoModelFactory):
    class Meta:
        model = RetainedSample

    org = factory.SubFactory(OrganizationFactory)
    meal = factory.SubFactory(MealFactory, org=same_org("..org"))


class IncidentFactory(DjangoModelFactory):
    class Meta:
        model = Incident

    org = factory.SubFactory(OrganizationFactory)
    title = factory.Sequence(lambda n: f"Sự cố {n}")
    state = IncidentState.REPORTED


class HoldFactory(DjangoModelFactory):
    class Meta:
        model = HoldAction

    org = factory.SubFactory(OrganizationFactory)
    incident = factory.SubFactory(IncidentFactory, org=same_org("..org"))
    scope_lot = factory.SubFactory(LotFactory, org=same_org("..org"))


class NotificationFactory(DjangoModelFactory):
    class Meta:
        model = Notification

    org = factory.SubFactory(OrganizationFactory)
    incident = factory.SubFactory(IncidentFactory, org=same_org("..org"))
    audience = Audience.INTERNAL
    subject = "Thông báo"
    body = "Nội dung"
    state_at_send = IncidentState.REPORTED


class EvidenceFactory(DjangoModelFactory):
    class Meta:
        model = EvidenceItem

    org = factory.SubFactory(OrganizationFactory)
    kind = EvidenceKind.NOTE
    note = "Ghi chú"
