# from __future__ import annotations
# from django.core.paginator import EmptyPage
# from rest_framework.pagination import PageNumberPagination
# from rest_framework.response import Response
# class CustomPageNumberPagination(PageNumberPagination):
#     page_size_query_param = "page_size"
#     page_size = 10
#     max_page_size = 100
#     def paginate_queryset(self, queryset, request, view=None):
#         self.request = request
#         self.view = view
#         page_size = self.get_page_size(request)
#         page_number = request.query_params.get(self.page_query_param, 1)
#         try:
#             # Create a paginator object
#             paginator = self.django_paginator_class(queryset, page_size)
#             # Get the page object
#             self.page = paginator.page(page_number)
#         except EmptyPage:
#             # If the page is out of range, set self.page to None
#             self.page = None
#             return []
#         # Return the data for the page
#         return list(self.page.object_list) if self.page else []
#     def get_paginated_response(self, data):
#         if self.page is None:
#             # If page is None, this means the requested page was out of range
#             return Response(
#                 {
#                     "count": self.page.paginator.count if self.page else 0,
#                     "page_size": (
#                         self.page.paginator.per_page if self.page else self.page_size
#                     ),
#                     "page_number": int(
#                         self.request.query_params.get(self.page_query_param, 1)
#                     ),
#                     "page_count": 0,
#                     "results": [],
#                 }
#             )
#         # Normal paginated response
#         return Response(
#             {
#                 "count": self.page.paginator.count,
#                 "page_size": self.page.paginator.per_page,
#                 "page_number": self.page.number,
#                 "page_count": len(data),
#                 "results": data,
#             }
#         )
# utils/pagination.py
from __future__ import annotations

from datetime import datetime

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
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }
        # Here we use CustomResponse instead of Response directly
        return CustomResponse(
            data=data, message="Data retrieved successfully", status_code=200, meta=meta
        )
