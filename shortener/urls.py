from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import CodeTemplateViewSet, ImportJobViewSet, ShortLinkViewSet, create_short_link

router = DefaultRouter()
router.register(r"short-links", ShortLinkViewSet, basename="shortlink")
router.register(r"import-jobs", ImportJobViewSet, basename="importjob")
router.register(r"code-templates", CodeTemplateViewSet, basename="codetemplate")

urlpatterns = [
    path("", include(router.urls)),
    path("short-links-create/", create_short_link, name="shortlink-create"),
]
