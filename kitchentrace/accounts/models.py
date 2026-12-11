from django.conf import settings
from django.db import models

from kitchentrace.core.literals import ROLES


class OrgQuerySet(models.QuerySet):
    def for_org(self, org):
        return self.filter(org=org)


class OrgManager(models.Manager):
    def get_queryset(self):
        return OrgQuerySet(self.model, using=self._db)

    def for_org(self, org):
        return self.get_queryset().for_org(org)


class Organization(models.Model):
    name = models.CharField(max_length=200, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Membership(models.Model):
    ROLE_CHOICES = [(r, r) for r in ROLES]
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships"
    )
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=32, choices=ROLE_CHOICES)

    class Meta:
        unique_together = [("user", "org")]

    def __str__(self):
        return f"{self.user}@{self.org}:{self.role}"
