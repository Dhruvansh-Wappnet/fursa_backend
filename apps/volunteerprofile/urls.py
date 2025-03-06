from __future__ import annotations

from django.urls import path

from .views import VolunteerProfileView
from .views import VolunteerQRCodeView

urlpatterns = [
    path("volunteer-profile/", VolunteerProfileView.as_view(), name="volunteer-profile"),
    path(
        "volunteer-profile/qr-code/", VolunteerQRCodeView.as_view(), name="volunteer_qr_code"
    ),
]
