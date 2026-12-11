from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from kitchentrace.lineage import views as trace_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("kitchentrace.accounts.urls")),
    path("", include("kitchentrace.operations.urls")),
    path("", include("kitchentrace.incidents.urls")),
    path("", include("kitchentrace.evidence.urls")),
    path("trace/", include("kitchentrace.lineage.urls")),
    path("", trace_views.home, name="home"),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
handler403 = "kitchentrace.lineage.views.forbidden_403"
handler404 = "kitchentrace.lineage.views.not_found_404"
