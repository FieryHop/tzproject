from django.urls import path

from .views import redirect_by_code

urlpatterns = [
    path("r/<str:code>/", redirect_by_code, name="redirect-by-code"),
]
