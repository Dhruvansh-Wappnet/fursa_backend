from __future__ import annotations

from django.urls import path

from .views import CalendarItemsView

urlpatterns = [
    path("calendar/", CalendarItemsView.as_view(), name="calendar-items"),
]
