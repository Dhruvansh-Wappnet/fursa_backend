from __future__ import annotations

from django_filters import DateFilter
from django_filters import FilterSet

from .models import Opportunity
from .models import Workshop


class OpportunityFilter(FilterSet):
    start_date = DateFilter(
        field_name="start_datetime__date", lookup_expr="gte", required=False
    )
    end_date = DateFilter(field_name="end_datetime__date", lookup_expr="lte", required=False)

    class Meta:
        model = Opportunity
        fields = ["start_date", "end_date"]


class WorkshopFilter(FilterSet):
    start_date = DateFilter(
        field_name="start_datetime__date", lookup_expr="gte", required=False
    )
    end_date = DateFilter(field_name="end_datetime__date", lookup_expr="lte", required=False)

    class Meta:
        model = Workshop
        fields = ["start_date", "end_date"]
