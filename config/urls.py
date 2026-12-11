from trace import views as trace_views

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("", include("operations.urls")),
    path("", include("incidents.urls")),
    path("", include("evidence.urls")),
    path("trace/", include("trace.urls")),
    path("", trace_views.home, name="home"),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
handler403 = "trace.views.forbidden_403"
handler404 = "trace.views.not_found_404"
