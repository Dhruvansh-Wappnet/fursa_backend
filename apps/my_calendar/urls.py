from __future__ import annotations

from django.urls import path

from .views import UploadICSView
from .views import UserCalendarItemsView

urlpatterns = [
    path("my-calendar/", UserCalendarItemsView.as_view(), name="user-calendar-items"),
    path("upload-ics/", UploadICSView.as_view(), name="upload-ics"),
]
