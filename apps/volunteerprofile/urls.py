from __future__ import annotations

from django.urls import path

from .views import AllVolunteersListView
from .views import AvailableVolunteersListView
from .views import QRCodeDownloadView
from .views import SyncUserStatisticsView
from .views import TopVolunteersView
from .views import UserCertificateView
from .views import VolunteerDetailView
from .views import VolunteerProfileView
from .views import VolunteerQRCodeView
from .views import VolunteerStatisticsListView
from .views import VolunteerVerificationAPIView

urlpatterns = [
    path("volunteer-profile/", VolunteerProfileView.as_view(), name="volunteer-profile"),
    path(
        "all-volunteers/",
        AllVolunteersListView.as_view(),
        name="all-volunteers",
    ),
    path(
        "volunteer-profile/qr-code/", VolunteerQRCodeView.as_view(), name="volunteer-qr-code"
    ),
    path(
        "statistics/", VolunteerStatisticsListView.as_view(), name="volunteer-statistics-list"
    ),
    path("statistics/top/", TopVolunteersView.as_view(), name="top-volunteers"),
    path(
        "available-volunteers/",
        AvailableVolunteersListView.as_view(),
        name="available-volunteers",
    ),
    path("user-certificates/", UserCertificateView.as_view(), name="user-certificates"),
    path("download-qr-code/", QRCodeDownloadView.as_view(), name="download-qr-code"),
    path("volunteer-detail/", VolunteerDetailView.as_view(), name="volunteer-detail"),
    path(
        "verify/<uuid:uuid>/", VolunteerVerificationAPIView.as_view(), name="volunteer-verify"
    ),
    path("sync-statistics/", SyncUserStatisticsView.as_view(), name="sync-user-statistics"),
]
