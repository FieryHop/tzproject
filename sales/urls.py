from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import ProductViewSet, RegistrationViewSet, CurrentProductView, RegistrationCreateWithProductView

router = DefaultRouter()
router.register(r"products", ProductViewSet, basename="sales-product")
router.register(r"registrations", RegistrationViewSet, basename="sales-registration")

urlpatterns = [
    path("", include(router.urls)),
    path("product/current/", CurrentProductView.as_view(), name="sales-current-product"),
    path("registration/create-with-product/", RegistrationCreateWithProductView.as_view(),
         name="sales-create-with-product"),
]
