"""Base classes that give each tenant model its organization rule."""

from django.db import models


class CrossOrgLink(ValueError):
    """A row points to a row of another organization. This is a code defect, not a user error."""


def _tenant_parent_fields(instance):
    """Foreign keys of `instance` whose target model has an `org` field."""
    for field in instance._meta.concrete_fields:
        if not field.is_relation or not field.many_to_one or field.name == "org":
            continue
        target = field.related_model
        if any(f.name == "org" for f in target._meta.concrete_fields):
            yield field


def assert_same_org(instance) -> None:
    """For each foreign key of `instance` to a tenant row: raise CrossOrgLink for a different organization.
    A child model compares the organizations of its two parents."""
    own_org = instance.org_id if hasattr(instance, "org_id") else None
    seen = {} if own_org is None else {"org": own_org}
    for field in _tenant_parent_fields(instance):
        if getattr(instance, field.attname) is None:
            continue
        seen[field.name] = getattr(instance, field.name).org_id
    if len(set(seen.values())) > 1:
        names = ", ".join(sorted(seen))
        raise CrossOrgLink(f"{instance._meta.label} links rows of different organizations: {names}")


class SameOrgMixin:
    """`save()` refuses a row that links two organizations."""

    def save(self, *args, **kwargs):
        update_fields = kwargs.get("update_fields")
        if update_fields is None or any(
            f.name in update_fields or f.attname in update_fields
            for f in _tenant_parent_fields(self)
        ):
            assert_same_org(self)
        super().save(*args, **kwargs)


class TenantQuerySet(models.QuerySet):
    def for_org(self, org):
        return self.filter(org=org)


class TenantModel(SameOrgMixin, models.Model):
    org = models.ForeignKey("accounts.Organization", on_delete=models.PROTECT, related_name="+")

    objects = TenantQuerySet.as_manager()

    class Meta:
        abstract = True
