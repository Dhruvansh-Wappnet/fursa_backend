from __future__ import annotations

import os
import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.authentication.models import CustomUser as User
from apps.base.models import BaseModel
from apps.opportunity.constants import LanguageChoices


class Tag(BaseModel):
    """
    Model to store hashtags extracted from post content
    """

    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Tag"
        verbose_name_plural = "Tags"
        ordering = ["name"]


class ForbiddenWord(BaseModel):
    word_en = models.CharField(max_length=255, blank=True, null=True)
    word_ar = models.CharField(max_length=255, blank=True, null=True)

    def __str__(self):
        return self.word_en or self.word_ar or "Unnamed Word"

    def clean(self):
        if not self.word_en and not self.word_ar:
            raise ValidationError("At least one word (English or Arabic) must be provided.")

    class Meta:
        verbose_name = "Forbidden Word"
        verbose_name_plural = "Forbidden Words"


class Post(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="posts")
    title_en = models.CharField(max_length=255, blank=True, null=True)
    title_ar = models.CharField(max_length=255, blank=True, null=True)
    idea_text_en = models.TextField(null=True, blank=True)
    idea_text_ar = models.TextField(null=True, blank=True)
    primary_language = models.CharField(
        max_length=2, choices=LanguageChoices.choices, default=LanguageChoices.ENGLISH
    )
    proposing_idea = models.BooleanField(default=False)
    needs_support = models.BooleanField(default=False)
    is_funding_required = models.BooleanField(default=False)
    is_displayed = models.BooleanField(default=True)  # New field to control visibility
    tags = models.ManyToManyField(Tag, blank=True, related_name="posts")

    def __str__(self):
        return self.title_en or self.title_ar or "Untitled Post"

    def clean(self):
        if not self.title_en and not self.title_ar:
            raise ValidationError("At least one title (English or Arabic) must be provided.")

    class Meta:
        ordering = ["-created_at"]


def get_post_image_path(instance, filename):
    import uuid

    return os.path.join(settings.STORAGE_PATH, "post_images", str(uuid.uuid4()), filename)


def get_reply_image_path(instance, filename):
    import uuid

    return os.path.join(settings.STORAGE_PATH, "reply_images", str(uuid.uuid4()), filename)


class PostImage(BaseModel):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="post_images")
    image = models.ImageField(upload_to=get_post_image_path)

    def __str__(self):
        return f"Image for Post: {self.post.title_en or self.post.title_ar}"


class Reply(BaseModel):
    text_en = models.TextField(blank=True, null=True)
    text_ar = models.TextField(blank=True, null=True)
    primary_language = models.CharField(
        max_length=2, choices=LanguageChoices.choices, default=LanguageChoices.ENGLISH
    )
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="replies")
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="replies")
    parent = models.ForeignKey(
        "self", on_delete=models.CASCADE, null=True, blank=True, related_name="child_replies"
    )
    is_displayed = models.BooleanField(default=True)  # New field to control visibility

    def __str__(self):
        return f"Reply by {self.user} on Post {self.post.id}"

    def clean(self):
        if not self.text_en and not self.text_ar:
            raise ValidationError("At least one text (English or Arabic) must be provided.")

    class Meta:
        ordering = ["-created_at"]


class ReplyImage(BaseModel):
    reply = models.ForeignKey(Reply, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to=get_reply_image_path)

    def __str__(self):
        return f"Image for Reply {self.reply.id}"


class Like(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="likes")
    post = models.ForeignKey(
        Post, on_delete=models.CASCADE, null=True, blank=True, related_name="likes"
    )
    reply = models.ForeignKey(
        Reply, on_delete=models.CASCADE, null=True, blank=True, related_name="likes"
    )
    is_liked = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "post"],
                condition=models.Q(reply__isnull=True),
                name="unique_user_post_like",
            ),
            models.UniqueConstraint(
                fields=["user", "reply"],
                condition=models.Q(post__isnull=True),
                name="unique_user_reply_like",
            ),
        ]
        ordering = ["-created_at"]

    def clean(self):
        if self.post and self.reply:
            raise ValidationError(
                "A like/dislike can only be associated with either a post or a reply, not both."
            )
        if not self.post and not self.reply:
            raise ValidationError(
                "A like/dislike must be associated with either a post or a reply."
            )

    def __str__(self):
        action = "liked" if self.is_liked else "disliked"
        if self.post:
            return f"{self.user.username} {action} Post: {self.post.title_en or self.post.title_ar}"
        return f"{self.user.username} {action} Reply: {self.reply.id}"


def extract_hashtags(text):
    """
    Extract hashtags from text content
    Returns a list of hashtags without the '#' symbol
    """
    if not text:
        return []
    # Extract hashtags using regex
    hashtags = re.findall(r"#(\w+)", text)
    # Remove duplicates and return
    return list(set(hashtags))


@receiver(post_save, sender=Post)
def process_post_hashtags(sender, instance, created, **kwargs):
    """
    Process hashtags in post content and link them to the post
    """
    # Extract hashtags from both English and Arabic text
    hashtags_en = extract_hashtags(instance.idea_text_en)
    hashtags_ar = extract_hashtags(instance.idea_text_ar)

    # Combine all unique hashtags
    all_hashtags = list(set(hashtags_en + hashtags_ar))

    if all_hashtags:
        # Clear existing tags if this is an update
        if not created:
            instance.tags.clear()

        # Create or get tag objects and add them to the post
        for tag_name in all_hashtags:
            tag, created = Tag.objects.get_or_create(name=tag_name.lower())
            instance.tags.add(tag)
