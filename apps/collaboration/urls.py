from __future__ import annotations

from django.urls import include
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import OrganizationViewSet
from .views import TaskViewSet
from .views import TeamMemberViewSet
from .views import TeamViewSet

# Create a router and register the OrganizationViewSet
router = DefaultRouter()
router.register(r"organizations", OrganizationViewSet, basename="organization")
router.register(r"teams", TeamViewSet, basename="team")
router.register(r"team-members", TeamMemberViewSet, basename="team-member")
router.register(r"tasks", TaskViewSet, basename="task")


# Include the router's URLs in the urlpatterns
urlpatterns = [
    path("", include(router.urls)),
]
