from __future__ import annotations

from django.urls import include
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import MarkAttendanceAPIView
from .views import TotalVolunteerHoursByDateRangeAPIView
from .views import VolunteerDetailsAPIView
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
]
