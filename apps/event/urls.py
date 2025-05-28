from __future__ import annotations

from django.urls import include
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import AdminEventDeletionActionView
from .views import EventFeedbackLikeViewSet
from .views import EventFeedbackViewSet
from .views import EventRegistrationViewSet
from .views import EventTimeSlotViewSet
from .views import EventViewSet
from .views import RequestEventDeletionView
from .views import UnregisterEventView

router = DefaultRouter()
router.register(r"events", EventViewSet, basename="event")
router.register(
    r"event-registrations", EventRegistrationViewSet, basename="event-registration"
)
router.register("event-feedback", EventFeedbackViewSet, basename="event-feedback")
router.register(
    "event-feedback-like", EventFeedbackLikeViewSet, basename="event-feedback-like"
)
router.register(r"event-time-slots", EventTimeSlotViewSet, basename="event-time-slot")

urlpatterns = [
    # Custom path for direct access to event registrations - must come before router URLs
    path(
        "event-registrations/<int:event_id>/",
        EventRegistrationViewSet.as_view({"get": "event_registrations_by_id"}),
    ),
    path("", include(router.urls)),
    path(
        "events/<int:event_id>/unregister/",
        UnregisterEventView.as_view(),
        name="unregister-event",
    ),
    path(
        "events/<int:event_id>/request-deletion/",
        RequestEventDeletionView.as_view(),
        name="request-event-deletion",
    ),
    path(
        "admin/event-deletion-action/",
        AdminEventDeletionActionView.as_view(),
        name="admin-event-deletion-action",
    ),
]
