# from django.urls import path, include
# from rest_framework.routers import DefaultRouter
# from .views import VolunteerProfileViewSet
# router = DefaultRouter()
# router.register(r"volunteer-profile", VolunteerProfileViewSet, basename="volunteer-profile")
# urlpatterns = [
#     path("", include(router.urls)),
# ]
from __future__ import annotations

from django.urls import path

from .views import UpdateVolunteerVerificationView

urlpatterns = [
    path(
        "volunteer/update-verification/",
        UpdateVolunteerVerificationView.as_view(),
        name="update-volunteer-verification",
    ),
]
