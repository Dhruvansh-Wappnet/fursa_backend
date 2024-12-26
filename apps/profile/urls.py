from __future__ import annotations

from django.urls import include
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import AchievementViewSet
from .views import InterestViewSet
from .views import SkillViewSet
from .views import VolunteerMonthlyStatsAPI
from .views import VolunteerStatisticsAPIView
from .views import VolunteerViewSet


router = DefaultRouter()
router.register(r"achievements", AchievementViewSet, basename="achievement")
router.register(r"skills", SkillViewSet, basename="skill")
router.register(r"interests", InterestViewSet, basename="interest")
router.register(r"volunteers", VolunteerViewSet, basename="volunteer")

urlpatterns = [
    path("", include(router.urls)),
    path(
        "volunteers/<int:pk>/statistics/",
        VolunteerStatisticsAPIView.as_view(),
        name="volunteer-statistics",
    ),
    path(
        "volunteers/monthly-stats/<int:volunteer_id>/",
        VolunteerMonthlyStatsAPI.as_view(),
        name="volunteer-monthly-stats",
    ),
]
