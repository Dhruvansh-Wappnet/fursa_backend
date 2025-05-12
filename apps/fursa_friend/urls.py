# template for uls.py
from __future__ import annotations

from django.urls import path

from . import views

app_name = "fursa_friend"

urlpatterns = [
    path(
        "admin/fursa_friend/list/",
        views.FursaFriendListView.as_view(),
        name="fursa_friend_list",
    ),
    path(
        "admin/fursa_friend/bulk_action/",
        views.FursaFriendBulkActionView.as_view(),
        name="bulk_action",
    ),
]
