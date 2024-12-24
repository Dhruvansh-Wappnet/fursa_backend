from __future__ import annotations

from django.urls import include
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import SponsorViewSet
from .views import TagViewSet

router = DefaultRouter()
router.register(r"tags", TagViewSet)
router.register(r"sponsors", SponsorViewSet)

urlpatterns = [
    path("", include(router.urls)),
]
