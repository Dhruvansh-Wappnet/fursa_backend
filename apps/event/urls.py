# urls.py
from __future__ import annotations

from django.urls import include
from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r"opportunities", views.OpportunityViewSet, basename="opportunity")
router.register(r"workshops", views.WorkshopViewSet, basename="workshop")
router.register(r"workshop-images", views.WorkshopImageViewSet, basename="workshop-image")
router.register(
    r"workshop-instructors",
    views.WorkshopInstructorViewSet,
    basename="workshop-instructor",
)


urlpatterns = [
    path("", include(router.urls)),
    path("events/", views.EventListView.as_view(), name="event-list"),
]
