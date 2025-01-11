from __future__ import annotations

from django.urls import include
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import OrganizationEventsAPIView
from .views import OrganizationHoursAPIView
from .views import OrganizationOpportunityVolunteersAPIView
from .views import OrganizationViewSet
from .views import RoleViewSet
from .views import TaskViewSet


# Create a router and register the OrganizationViewSet
router = DefaultRouter()
router.register(r"organizations", OrganizationViewSet, basename="organization")
router.register(r"roles", RoleViewSet, basename="role")
router.register(r"tasks", TaskViewSet, basename="task")


# Include the router's URLs in the urlpatterns
urlpatterns = [
    path("", include(router.urls)),
    path(
        "organization-hours/",
        OrganizationHoursAPIView.as_view(),
        name="organization-hours",
    ),
    path(
        "organization/<str:organization_id>/events/",
        OrganizationEventsAPIView.as_view(),
        name="organization-events",
    ),
    path(
        "organization/<int:organization_id>/opportunity-volunteers/",
        OrganizationOpportunityVolunteersAPIView.as_view(),
        name="organization-opportunity-volunteers",
    ),
]
