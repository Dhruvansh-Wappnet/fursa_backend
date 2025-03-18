from __future__ import annotations

from django.urls import include
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import SponsorTypeListView
from .views import SponsorViewSet

# Create a router and register our viewset
router = DefaultRouter()
router.register(r"sponsors", SponsorViewSet, basename="sponsor")

urlpatterns = [
    path("", include(router.urls)),
    path("sponsor-types/", SponsorTypeListView.as_view(), name="sponsor-types"),
]
