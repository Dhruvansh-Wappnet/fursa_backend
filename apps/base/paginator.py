from __future__ import annotations

from datetime import datetime
from datetime import timezone

from rest_framework.pagination import PageNumberPagination

from .response import CustomResponse


class CustomPagination(PageNumberPagination):
    page_size_query_param = "limit"
    max_page_size = 100

    def get_paginated_response(self, data):
        meta = {
            "pagination": {
                "page": self.page.number,
                "limit": self.get_page_size(self.request),
                "total": self.page.paginator.count,
                "total_pages": self.page.paginator.num_pages,
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        # Here we use CustomResponse instead of Response directly
        return CustomResponse(
            data=data, message="Data retrieved successfully", status_code=200, meta=meta
        )
