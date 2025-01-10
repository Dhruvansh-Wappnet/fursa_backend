from __future__ import annotations

from django.urls import include
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import FeedbackAPIView
from .views import GenerateQRCodeAPIView
from .views import MarkAttendanceAPIView
from .views import RegistrationCheckAPIView
from .views import TotalVolunteerHoursByDateRangeAPIView
from .views import VolunteerDetailsAPIView
from .views import VolunteerEventsAPIView
from .views import VolunteerRegistrationViewSet
from .views import VolunteerStatsViewSet
from .views import VolunteerViewSet


router = DefaultRouter()
router.register(
    r"volunteer-registrations",
    VolunteerRegistrationViewSet,
    basename="volunteer-registration",
)

router.register(r"volunteers", VolunteerViewSet, basename="volunteer")

urlpatterns = [
    path("", include(router.urls)),
    path("mark-attendance/", MarkAttendanceAPIView.as_view(), name="mark-attendance"),
    path(
        "volunteer-statistics/",
        VolunteerStatsViewSet.as_view(),
        name="volunteer-statistics",
    ),
    path(
        "volunteer-hours-by-year/",
        TotalVolunteerHoursByDateRangeAPIView.as_view(),
        name="total-volunteer-hours-by-year",
    ),
    path(
        "volunteer-year-details/",
        VolunteerDetailsAPIView.as_view(),
        name="volunteer-hours-current-year",
    ),
    path("submit-feedback/", FeedbackAPIView.as_view(), name="submit-feedback"),
    path(
        "check-registration/",
        RegistrationCheckAPIView.as_view(),
        name="check-registration",
    ),
    path("generate-qr-code/", GenerateQRCodeAPIView.as_view(), name="generate_qr_code"),
    path(
        "volunteer-events/",
        VolunteerEventsAPIView.as_view(),
        name="volunteer-events",
    ),
]
