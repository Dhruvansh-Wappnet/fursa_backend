from __future__ import annotations

from rest_framework import filters
from rest_framework.viewsets import ModelViewSet

from .models import Achievement
from .models import Interest
from .models import Skill
from .models import Volunteer
from .serializers import AchievementSerializer
from .serializers import InterestSerializer
from .serializers import SkillSerializer
from .serializers import VolunteerSerializer
from apps.base.paginator import CustomPageNumberPagination


class AchievementViewSet(ModelViewSet):
    queryset = Achievement.objects.all()
    serializer_class = AchievementSerializer
    pagination_class = CustomPageNumberPagination
    filter_backends = [filters.SearchFilter]
    search_fields = ["title", "achieved_date"]


class SkillViewSet(ModelViewSet):
    queryset = Skill.objects.all()
    serializer_class = SkillSerializer
    pagination_class = CustomPageNumberPagination
    filter_backends = [filters.SearchFilter]
    search_fields = ["name"]


class InterestViewSet(ModelViewSet):
    queryset = Interest.objects.all()
    serializer_class = InterestSerializer
    pagination_class = CustomPageNumberPagination
    filter_backends = [filters.SearchFilter]
    search_fields = ["name"]


class VolunteerViewSet(ModelViewSet):
    queryset = Volunteer.objects.all()
    serializer_class = VolunteerSerializer
    http_method_names = ["get", "put", "patch"]
    lookup_field = "id"
