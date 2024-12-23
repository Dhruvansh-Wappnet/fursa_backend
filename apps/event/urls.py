# urls.py
from __future__ import annotations

from django.urls import include
from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r"events", views.EventViewSet, basename="event")
router.register(r"opportunities", views.OpportunityViewSet, basename="opportunity")
router.register(r"applications", views.ApplicationViewSet, basename="application")

urlpatterns = [
    path(
        "events/images/<int:pk>/delete/",
        views.EventImageDeleteAPIView.as_view(),
        name="event-image-delete",
    ),
    path("", include(router.urls)),
]
