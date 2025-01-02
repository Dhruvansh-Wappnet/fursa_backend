from __future__ import annotations

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters as drf_filters
from rest_framework.viewsets import ModelViewSet

from apps.achievement.filters import AchievementFilter
from apps.achievement.models import Achievement
from apps.achievement.serializers import AchievementSerializer
from apps.base.paginator import CustomPageNumberPagination


# Create your views here.
class AchievementViewSet(ModelViewSet):
    serializer_class = AchievementSerializer
    pagination_class = CustomPageNumberPagination
    filter_backends = [drf_filters.SearchFilter, DjangoFilterBackend]
    search_fields = ["title"]
    filterset_class = AchievementFilter

    def get_queryset(self):
        return Achievement.objects.all().order_by("-achieved_date")
