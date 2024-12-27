from __future__ import annotations

from django_filters import rest_framework as filters

from .models import Achievement


class AchievementFilter(filters.FilterSet):
    start_date = filters.DateFilter(field_name="achieved_date", lookup_expr="gte")
    end_date = filters.DateFilter(field_name="achieved_date", lookup_expr="lte")

    class Meta:
        model = Achievement
        fields = ["start_date", "end_date"]
