from __future__ import annotations

from django.urls import path

from apps.organizationprofile.views import AllProfilesListView
from apps.organizationprofile.views import ListOrganizationsView
from apps.organizationprofile.views import OrganizerProfileView

urlpatterns = [
    path("organization-profile/", OrganizerProfileView.as_view(), name="organizer-profile"),
    path("all-profiles/", AllProfilesListView.as_view(), name="all-profiles"),
    path("list-organizations/", ListOrganizationsView.as_view(), name="list-organizations"),
]
