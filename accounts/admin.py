from django.contrib import admin
from accounts.models import Organization, Membership

admin.site.register(Organization)
admin.site.register(Membership)
