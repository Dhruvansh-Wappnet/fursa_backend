from __future__ import annotations

from django.urls import include
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import EventRegistrationViewSet
from .views import EventViewSet

router = DefaultRouter()
router.register(r"events", EventViewSet, basename="event")
router.register(
    r"event-registrations", EventRegistrationViewSet, basename="event-registration"
)

urlpatterns = [
    path("", include(router.urls)),
]
