from __future__ import annotations

from django.db import models

from apps.authentication.models import CustomUser as User
from apps.base.models import BaseModel
from apps.base.utils import get_post_media_path
from apps.community.constants import ImpressionType as it
from apps.community.constants import MediaType


class Post(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="posts")
    title = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)
    is_idea = models.BooleanField(default=False)
    organizing_support = models.BooleanField(default=False)

    def __str__(self):
        return self.title


class Reply(BaseModel):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="replies")
    user = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="replies"
    )
    reply_to = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="replies_to",
        help_text="Replying to another reply",
    )
    content = models.TextField()

    def __str__(self):
        return f"Reply by {self.user} on {self.post.title}"

    class Meta:
        ordering = ["-created_at"]


class PostMedia(BaseModel):
    post = models.ForeignKey(
        Post, on_delete=models.CASCADE, related_name="media", null=True, blank=True
    )
    reply = models.ForeignKey(
        Reply,
        on_delete=models.CASCADE,
        related_name="media",
        null=True,
        blank=True,
    )
    media_type = models.CharField(
        max_length=10, choices=MediaType.choices, default=MediaType.IMAGE
    )
    file = models.FileField(upload_to=get_post_media_path)

    def __str__(self):
        if self.post:
            return f"{self.media_type.capitalize()} for Post: {self.post.title}"
        elif self.reply:
            return f"{self.media_type.capitalize()} for Reply: {self.reply.id}"
        return f"{self.media_type.capitalize()} Media"


class Impression(BaseModel):
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="impressions",
    )
    reply = models.ForeignKey(
        Reply,
        on_delete=models.CASCADE,
        related_name="impressions",
        null=True,
        blank=True,
    )
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="post_impressions",
    )
    impression_type = models.CharField(max_length=20, choices=it.choices)
    is_active = models.BooleanField(default=False)

    def __str__(self):
        if self.post:
            return (
                f"{self.impression_type.capitalize()} by {self.user or 'Anonymous'} on "
                f"Post: {self.post.title}"
            )
        if self.reply:
            return (
                f"{self.impression_type.capitalize()} by {self.user or 'Anonymous'} on "
                f"Reply: {self.reply.content}"
            )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["post", "user", "impression_type"],
                name="unique_user_impression_post_only",
                condition=models.Q(reply__isnull=True),
            ),
            models.UniqueConstraint(
                fields=["post", "reply", "user", "impression_type"],
                name="unique_user_impression_post_and_reply",
                condition=models.Q(reply__isnull=False),
            ),
        ]
