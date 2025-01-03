from __future__ import annotations

from django.db import transaction
from rest_framework import status
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from .constants import MediaType
from .models import Post
from .models import PostMedia
from .serializers import PostMediaSerializer
from .serializers import PostSerializer


class PostViewSet(viewsets.ModelViewSet):
    serializer_class = PostSerializer
    parser_classes = (MultiPartParser, FormParser)

    def get_queryset(self):
        """
        This could be customized based on your requirements.
        Currently returns all posts,
        but you might want to filter based on user or other criteria.
        """
        return Post.objects.all().select_related("user").prefetch_related("media")

    @action(detail=True, methods=["POST"], url_path="add-media")
    def add_media(self, request, pk=None):
        """
        Custom action to add media to an existing post
        """
        post = self.get_object()

        # Ensure the requesting user owns the post
        if post.user != request.user:
            return Response(
                {"detail": "You don't have permission to add media to this post."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = PostMediaSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(post=post)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["DELETE"], url_path="remove-media/(?P<media_id>[^/.]+)")
    def remove_media(self, request, pk=None, media_id=None):
        """
        Custom action to remove media from a post
        """
        post = self.get_object()

        # Ensure the requesting user owns the post
        if post.user != request.user:
            return Response(
                {"detail": "You don't have permission to remove media from this post."},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            media = post.media.get(id=media_id)
            media.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)
        except PostMedia.DoesNotExist:
            return Response({"detail": "Media not found."}, status=status.HTTP_404_NOT_FOUND)

    def perform_create(self, serializer):
        """
        Override create method to handle media files if they're included
        """
        with transaction.atomic():
            post = serializer.save()

            # Handle media files if they're included in the request
            media_files = self.request.FILES.getlist("media")
            for media_file in media_files:
                PostMedia.objects.create(
                    post=post,
                    file=media_file,
                    media_type=self.request.data.get("media_type", MediaType.IMAGE),
                )
