from django.contrib import admin
from django.urls import include, path

from kitchentrace.core.views import HomeView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("i18n/", include("django.conf.urls.i18n")),
    path("accounts/", include("kitchentrace.accounts.urls")),
    path("", include("kitchentrace.operations.urls")),
    path("", include("kitchentrace.incidents.urls")),
    path("", include("kitchentrace.evidence.urls")),
    path("trace/", include("kitchentrace.lineage.urls")),
    path("", HomeView.as_view(), name="home"),
]
handler400 = "kitchentrace.core.views.bad_request"
handler403 = "kitchentrace.core.views.permission_denied"
handler404 = "kitchentrace.core.views.page_not_found"
handler500 = "kitchentrace.core.views.server_error"
