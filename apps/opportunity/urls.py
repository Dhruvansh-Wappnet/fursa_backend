from __future__ import annotations

from django.urls import include
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import AdminOpportunityDeletionActionView
from .views import certificate_preview
from .views import CertificateDownloadURLView
from .views import DeleteAllRolesView
from .views import DeleteAllTimeSlotsView
from .views import DeleteOpportunityImageView
from .views import FeedbackLikeView
from .views import GetOpportunityDetails
from .views import ImageDownloadURLView
from .views import LearnServeOpportunityRegistrationListView
from .views import LearnServeOpportunityRegistrationView
from .views import LearnServeOpportunityTimeSlotViewSet
from .views import LearnServeOpportunityViewSet
from .views import LearnServeUnregisterView
from .views import ListAllOpportunities
from .views import ListOpportunities
from .views import ListUserOpportunities
from .views import OpportunityFeedbackViewSet
from .views import OpportunityViewSet
from .views import RequestOpportunityDeletionView
from .views import ScanPermissionBulkUpdateView
from .views import ScanPermissionListView
from .views import UnregisterLearnServeOpportunityView
from .views import UnregisterVolunteerOpportunityView
from .views import UpdateAttendanceView
from .views import VolunteerAttendanceHistoryView
from .views import VolunteerAttendanceView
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
router.register(
    r"opportunity-feedbacks", OpportunityFeedbackViewSet, basename="opportunity-feedback"
)

urlpatterns = [
    path(
        "volunteer-opportunity-registrations/",
        VolunteerOpportunityRegistrationViewSet.as_view(
            {"get": "list", "post": "create", "patch": "update_assignment"}
        ),
        name="volunteer-opportunity-registrations-list",
    ),
    path(
        "volunteer-opportunity-registrations/direct-register/",
        VolunteerOpportunityRegistrationViewSet.as_view({"post": "direct_register"}),
        name="volunteer-opportunity-direct-register",
    ),
    path(
        "volunteer-opportunity-registrations/direct-unregister/",
        VolunteerOpportunityRegistrationViewSet.as_view({"post": "direct_unregister"}),
        name="volunteer-opportunity-direct-unregister",
    ),
    path(
        "scan-permissions/bulk-update/",
        ScanPermissionBulkUpdateView.as_view(),
        name="scan-permission-bulk-update",
    ),
    path(
        "scan-permissions/list/",
        ScanPermissionListView.as_view(),
        name="scan-permission-list",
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
    path(
        "list-user-opportunities/",
        ListUserOpportunities.as_view(),
        name="list_user_opportunities",
    ),
    path(
        "learn-serve-opportunity-registrations/",
        LearnServeOpportunityRegistrationView.as_view(),
        name="register-learn-serve-opportunity",
    ),
    path(
        "learnserve/<int:opportunity_id>/unregister/<int:user_id>/",
        LearnServeUnregisterView.as_view(),
        name="learnserve-unregister",
    ),
    path(
        "learn-serve-opportunities/<int:opportunity_id>/registrations/",
        LearnServeOpportunityRegistrationListView.as_view(),
        name="learn-serve-opportunity-registrations-list",
    ),
    path(
        "learn-serve-opportunities/<int:opportunity_id>/update-attendance/",
        UpdateAttendanceView.as_view(),
        name="update-attendance",
    ),
    path(
        "opportunity-feedback/<int:feedback_id>/like/",
        FeedbackLikeView.as_view(),
        name="opportunity-feedback-like",
    ),
    path(
        "volunteer-attendance/scan/",
        VolunteerAttendanceView.as_view(),
        name="volunteer-attendance-scan",
    ),
    path(
        "volunteer-attendance/history/",
        VolunteerAttendanceHistoryView.as_view(),
        name="volunteer-attendance-history",
    ),
    path(
        "delete-time-slots/<int:opportunity_id>/",
        DeleteAllTimeSlotsView.as_view(),
        name="delete-time-slot",
    ),
    path(
        "delete-roles/<int:opportunity_id>/",
        DeleteAllRolesView.as_view(),
        name="delete-roles",
    ),
    path(
        "delete-opportunity-image/",
        DeleteOpportunityImageView.as_view(),
        name="delete-opportunity-image",
    ),
    path(
        "volunteer-opportunities/<int:opportunity_id>/unregister/",
        UnregisterVolunteerOpportunityView.as_view(),
        name="unregister-volunteer-opportunity",
    ),
    path(
        "learn-serve-opportunities/<int:opportunity_id>/unregister/",
        UnregisterLearnServeOpportunityView.as_view(),
        name="unregister-learn-serve-opportunity",
    ),
    path(
        "opportunities/<int:opportunity_id>/request-deletion/",
        RequestOpportunityDeletionView.as_view(),
        name="request-opportunity-deletion",
    ),
    path(
        "admin/opportunity-deletion-action/",
        AdminOpportunityDeletionActionView.as_view(),
        name="admin-opportunity-deletion-action",
    ),
    path("download-url/", ImageDownloadURLView.as_view(), name="image-download-url"),
    path(
        "certificate/preview/<int:registration_id>/",
        certificate_preview,
        name="certificate_preview",
    ),
    path(
        "download-certificate/",
        CertificateDownloadURLView.as_view(),
        name="download-certificate",
    ),
]
