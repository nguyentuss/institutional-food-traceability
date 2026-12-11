from django.contrib import admin

from kitchentrace.accounts.models import Membership, Organization

admin.site.register(Organization)
admin.site.register(Membership)
