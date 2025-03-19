from __future__ import annotations

from django.urls import path

from .views import DeleteNotificationView
from .views import MarkNotificationReadView
from .views import UserNotificationListView

urlpatterns = [
    path("notifications/", UserNotificationListView.as_view(), name="user-notifications"),
    path(
        "notifications/mark-read/",
        MarkNotificationReadView.as_view(),
        name="mark-notifications-read",
    ),
    path(
        "notifications/delete/", DeleteNotificationView.as_view(), name="delete-notifications"
    ),
]
