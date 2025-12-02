from __future__ import annotations

from django.urls import path

from .views import BannerImageListView
from .views import MasterChoiceListView
from .views import health_check

urlpatterns = [
    path("choices/<str:choice_type>/", MasterChoiceListView.as_view(), name="get_choices"),
    path("banner-images/", BannerImageListView.as_view(), name="banner-images"),
]
