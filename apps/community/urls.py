from __future__ import annotations

from django.urls import include
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import ImpressionViewSet
from .views import PostViewSet
from .views import ReplyViewSet

router = DefaultRouter()
router.register(r"posts", PostViewSet, basename="post")
router.register(r"impressions", ImpressionViewSet, basename="impression")
router.register(r"replies", ReplyViewSet, basename="reply")


urlpatterns = [
    path("", include(router.urls)),
]
