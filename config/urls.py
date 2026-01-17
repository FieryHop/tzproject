from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("shortener.urls")),
    path("api/v1/sales/", include("sales.urls")),
    path("api/sales/", include("sales.urls")),
    path("", include("shortener.urls_redirect")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
