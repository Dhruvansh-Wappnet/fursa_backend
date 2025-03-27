from __future__ import annotations

from django.urls import include
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import GetOpportunityDetails
from .views import ListOpportunities
from .views import OpportunityViewSet
from .views import RegisterForOpportunity
from apps.opportunity.views import LearnServeOpportunityViewSet

router = DefaultRouter()
router.register(r"opportunities", OpportunityViewSet, basename="opportunity")
router.register(
    r"learn-serve-opportunities",
    LearnServeOpportunityViewSet,
    basename="learn-serve-opportunity",
)


urlpatterns = [
    path("", include(router.urls)),
    path(
        "volunteer-opportunities/", ListOpportunities.as_view(), name="list_opportunities"
    ),  # Single listing API
    path(
        "opportunities/<int:opportunity_id>/details/",
        GetOpportunityDetails.as_view(),
        name="opportunity_details",
    ),
    path(
        "opportunities/<int:opportunity_id>/register/<str:token>/",
        RegisterForOpportunity.as_view(),
        name="register_opportunity",
    ),
]
