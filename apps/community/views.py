from __future__ import annotations

from datetime import datetime

from django.db.models import Count
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Impression
from .models import Post
from .models import Reply
from .serializers import PostImpressionSerializer
from .serializers import PostSerializer
from .serializers import ReplySerializer
from apps.base.paginator import CustomPageNumberPagination


class PostViewSet(viewsets.ModelViewSet):
    queryset = Post.objects.all()
    serializer_class = PostSerializer
    pagination_class = CustomPageNumberPagination
    # parser_classes = [MultiPartParser, FormParser]

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                "start_date",
                openapi.IN_QUERY,
                description="Start date for the date range (YYYY-MM-DD)",
                type=openapi.TYPE_STRING,
            ),
            openapi.Parameter(
                "end_date",
                openapi.IN_QUERY,
                description="End date for the date range (YYYY-MM-DD)",
                type=openapi.TYPE_STRING,
            ),
            openapi.Parameter(
                "is_idea",
                openapi.IN_QUERY,
                description="Filter by 'is_idea' field (True or False)",
                type=openapi.TYPE_BOOLEAN,
            ),
            openapi.Parameter(
                "order_by_impressions",
                openapi.IN_QUERY,
                description=(
                    "Boolean flag to order posts by impressions count. "
                    "Pass 'true' to order by impressions count."
                ),
                type=openapi.TYPE_BOOLEAN,
            ),
        ]
    )
    def list(self, request, *args, **kwargs):
        # Start with the default queryset
        queryset = Post.objects.all()

        # Get query parameters for date range and is_idea
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")
        is_idea = request.query_params.get("is_idea")
        order_by_impressions = request.query_params.get("order_by_impressions")

        # Apply date range filter if provided
        if start_date:
            try:
                start_date = datetime.strptime(start_date, "%Y-%m-%d").date()
                queryset = queryset.filter(created_at__date__gte=start_date)
            except ValueError:
                return Response(
                    {"detail": "Invalid start_date format. Use YYYY-MM-DD."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if end_date:
            try:
                end_date = datetime.strptime(end_date, "%Y-%m-%d").date()
                queryset = queryset.filter(created_at__date__lte=end_date)
            except ValueError:
                return Response(
                    {"detail": "Invalid end_date format. Use YYYY-MM-DD."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        # Apply filter for 'is_idea' if provided
        if is_idea is not None:
            try:
                is_idea = is_idea.lower() == "true"
                queryset = queryset.filter(is_idea=is_idea)
            except ValueError:
                return Response(
                    {"detail": "Invalid is_idea value. Use True or False."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        # Order by impressions count only if 'order_by_impressions' is 'true'
        if order_by_impressions and order_by_impressions.lower() == "true":
            queryset = queryset.annotate(impression_count=Count("impressions")).order_by(
                "-impression_count", "-created_at"
            )
        else:
            queryset = queryset.order_by("-created_at")

        # Apply pagination
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = PostSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        # Serialize the queryset if no pagination is used
        serializer = PostSerializer(queryset, many=True)
        return Response(serializer.data)


class ReplyViewSet(viewsets.ModelViewSet):
    queryset = Reply.objects.all()
    serializer_class = ReplySerializer
    pagination_class = CustomPageNumberPagination

    @action(detail=False, methods=["get"], url_path="post/(?P<post_id>[^/.]+)")
    def get_post_replies(self, request, post_id=None):
        """
        Fetch all replies for a particular post with pagination.
        """
        # Get the replies for the given post ID
        replies = Reply.objects.filter(post_id=post_id).order_by("-created_at")

        # Apply pagination to the queryset
        paginator = self.pagination_class()
        paginated_replies = paginator.paginate_queryset(replies, request)

        # Serialize the paginated data
        serializer = self.get_serializer(paginated_replies, many=True)

        # Return the paginated response
        return paginator.get_paginated_response(serializer.data)


class ImpressionViewSet(viewsets.ModelViewSet):
    queryset = Impression.objects.all()
    serializer_class = PostImpressionSerializer
    pagination_class = CustomPageNumberPagination

    def get_queryset(self):
        queryset = super().get_queryset()
        post_id = self.request.query_params.get("post")
        reply_id = self.request.query_params.get("reply")
        user_id = self.request.query_params.get("user")

        if post_id:
            queryset = queryset.filter(post_id=post_id)
        if reply_id:
            queryset = queryset.filter(reply_id=reply_id)
        if user_id:
            queryset = queryset.filter(user_id=user_id)
        return queryset

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=False, methods=["get"], url_path="post/(?P<post_id>[^/.]+)")
    def get_post_impressions(self, request, post_id=None):
        impressions = Impression.objects.filter(post_id=post_id)
        page = self.paginate_queryset(impressions)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(impressions, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"], url_path="reply/(?P<reply_id>[^/.]+)")
    def get_reply_impressions(self, request, reply_id=None):
        """
        Fetch all impressions for a particular reply.
        """
        impressions = Impression.objects.filter(reply_id=reply_id)
        page = self.paginate_queryset(impressions)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(impressions, many=True)
        return Response(serializer.data)
