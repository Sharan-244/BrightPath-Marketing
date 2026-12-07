"""Root URL configuration for BrightPath Digital Marketing Platform."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("core.urls")),
    path("accounts/", include("accounts.urls")),
    path("workspace/", include("workspace.urls")),
    path("catalog/", include("catalog.urls")),
    path("campaigns/", include("campaigns.urls")),
    path("content-studio/", include("content_studio.urls")),
    path("contacts/", include("customers.urls")),
    path("analytics/", include("analytics.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler403 = "core.views.error_403"
handler404 = "core.views.error_404"
handler500 = "core.views.error_500"
