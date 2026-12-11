from django.contrib import admin
from django.urls import include, path

from kitchentrace.core.views import HomeView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("kitchentrace.accounts.urls")),
    path("", include("kitchentrace.operations.urls")),
    path("", include("kitchentrace.incidents.urls")),
    path("", include("kitchentrace.evidence.urls")),
    path("trace/", include("kitchentrace.lineage.urls")),
    path("", HomeView.as_view(), name="home"),
]
handler403 = "kitchentrace.core.views.permission_denied"
handler404 = "kitchentrace.core.views.page_not_found"
