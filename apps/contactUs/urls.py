from __future__ import annotations

from django.urls import include
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import ContactUsViewSet

router = DefaultRouter()
router.register(r"contact-us", ContactUsViewSet, basename="contactus")

urlpatterns = [
    path("", include(router.urls)),
]
