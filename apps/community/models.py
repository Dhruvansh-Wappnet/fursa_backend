from __future__ import annotations

from django.db import models

from apps.authentication.models import CustomUser as User
from apps.base.models import BaseModel
from apps.base.utils import get_post_media_path
from apps.community.constants import MediaType


class Post(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="posts")
    title = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)
    is_idea = models.BooleanField(default=False)
    organizing_support = models.BooleanField(default=False)

    def __str__(self):
        return self.title


class PostMedia(BaseModel):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="media")
    media_type = models.CharField(
        max_length=10, choices=MediaType.choices, default=MediaType.IMAGE
    )
    file = models.FileField(upload_to=get_post_media_path)

    def __str__(self):
        return f"{self.media_type.capitalize()} for Post: {self.post.title}"
