from __future__ import annotations

from django.urls import include
from django.urls import path
from rest_framework.routers import DefaultRouter


# Create a router and register our viewset
router = DefaultRouter()


urlpatterns = [
    path("", include(router.urls)),
]
