from __future__ import annotations

from django.urls import include
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import GetOpportunityDetails
from .views import LearnServeOpportunityTimeSlotViewSet
from .views import LearnServeOpportunityViewSet
from .views import ListAllOpportunities
from .views import ListOpportunities
from .views import OpportunityViewSet
from .views import VolunteerOpportunityRegistrationViewSet
from .views import VolunteerOpportunityRoleViewSet
from .views import VolunteerOpportunityTeamViewSet

router = DefaultRouter()
router.register(
    r"volunteer-opportunities", OpportunityViewSet, basename="volunteer-opportunity"
)
router.register(
    r"learn-serve-opportunities",
    LearnServeOpportunityViewSet,
    basename="learn-serve-opportunity",
)
router.register(
    r"volunteer-opportunity-roles",
    VolunteerOpportunityRoleViewSet,
    basename="volunteer-opportunity-role",
)
router.register(
    r"volunteer-opportunity-registrations",
    VolunteerOpportunityRegistrationViewSet,
    basename="volunteer-opportunity-registration",
)
router.register(
    r"volunteer-opportunity-teams",
    VolunteerOpportunityTeamViewSet,
    basename="volunteer-opportunity-team",
)
router.register(r"time-slots", LearnServeOpportunityTimeSlotViewSet, basename="time-slots")

urlpatterns = [
    path(
        "volunteer-opportunity-registrations/",
        VolunteerOpportunityRegistrationViewSet.as_view(
            {"get": "list", "post": "create", "patch": "update_assignment"}
        ),
        name="volunteer-opportunity-registrations-list",
    ),
    path("", include(router.urls)),
    path(
        "list-volunteer-opportunities/", ListOpportunities.as_view(), name="list_opportunities"
    ),
    path(
        "opportunities/<int:opportunity_id>/details/",
        GetOpportunityDetails.as_view(),
        name="opportunity_details",
    ),
    path(
        "list-all-opportunities/",
        ListAllOpportunities.as_view(),
        name="list_all_opportunities",
    ),
]
