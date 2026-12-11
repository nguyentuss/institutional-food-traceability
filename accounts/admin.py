from django.contrib import admin

from accounts.models import Membership, Organization

admin.site.register(Organization)
admin.site.register(Membership)
