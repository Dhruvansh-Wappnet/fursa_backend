from __future__ import annotations

from django.urls import path

from .views import BannerImageListView
from .views import CheckLicenseRequirementView
from .views import MasterChoiceListView
from .views import proxy_image

urlpatterns = [
    path("choices/<str:choice_type>/", MasterChoiceListView.as_view(), name="get_choices"),
    path("banner-images/", BannerImageListView.as_view(), name="banner-images"),
    path("proxy-image/", proxy_image, name="proxy-image"),
    path(
        "check-license-requirement/",
        CheckLicenseRequirementView.as_view(),
        name="check-license-requirement",
    ),
]
