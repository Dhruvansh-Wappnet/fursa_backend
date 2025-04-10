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
    # Custom path for direct access to event registrations - must come before router URLs
    path(
        "event-registrations/<int:event_id>/",
        EventRegistrationViewSet.as_view({"get": "event_registrations_by_id"}),
    ),
    path("", include(router.urls)),
]
