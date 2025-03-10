from __future__ import annotations

from django.urls import path

from apps.organizationprofile.views import OrganizerProfileView

urlpatterns = [
    path("organization-profile/", OrganizerProfileView.as_view(), name="organizer-profile"),
]
