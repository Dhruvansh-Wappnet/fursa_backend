from __future__ import annotations

from django.urls import path

from .views import AvailableVolunteersListView
from .views import TopVolunteersView
from .views import VolunteerProfileView
from .views import VolunteerQRCodeView
from .views import VolunteerStatisticsListView
from .views import VolunteerStatisticsSummaryView

urlpatterns = [
    path("volunteer-profile/", VolunteerProfileView.as_view(), name="volunteer-profile"),
    path(
        "volunteer-profile/qr-code/", VolunteerQRCodeView.as_view(), name="volunteer-qr-code"
    ),
    path(
        "statistics/", VolunteerStatisticsListView.as_view(), name="volunteer-statistics-list"
    ),
    path(
        "statistics/summary/",
        VolunteerStatisticsSummaryView.as_view(),
        name="volunteer-statistics-summary",
    ),
    path("statistics/top/", TopVolunteersView.as_view(), name="top-volunteers"),
    path(
        "available-volunteers/",
        AvailableVolunteersListView.as_view(),
        name="available-volunteers",
    ),
]
