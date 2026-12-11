"""Base classes that give each tenant model its organization rule."""

from django.db import models


class TenantQuerySet(models.QuerySet):
    def for_org(self, org):
        return self.filter(org=org)


class TenantModel(models.Model):
    org = models.ForeignKey("accounts.Organization", on_delete=models.PROTECT, related_name="+")

    objects = TenantQuerySet.as_manager()

    class Meta:
        abstract = True
