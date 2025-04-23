from __future__ import annotations

from django.urls import path

from .views import CalendarItemsView
from .views import ManageCalendarItemView
from .views import UserCalendarItemsView

urlpatterns = [
    path("calendar/", CalendarItemsView.as_view(), name="calendar-items"),
    path("my-calendar/", UserCalendarItemsView.as_view(), name="user-calendar-items"),
    path("my-calendar/save/", ManageCalendarItemView.as_view(), name="save-calendar-item"),
    path(
        "my-calendar/<str:calendar_id>/",
        ManageCalendarItemView.as_view(),
        name="manage-calendar-item",
    ),
]
