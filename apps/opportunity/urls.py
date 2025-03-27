from __future__ import annotations

from django.urls import include
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import AuthenticateUser
from .views import GetOpportunityDetails
from .views import ListOpportunities
from .views import OpportunityViewSet
from .views import RegisterForOpportunity

router = DefaultRouter()
router.register(r"opportunities", OpportunityViewSet, basename="opportunity")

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
    path("auth/", AuthenticateUser.as_view(), name="authenticate_user"),
]
