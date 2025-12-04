# faq/models.py
from __future__ import annotations

from django.db import models

from apps.base.models import BaseModel


class FAQ(BaseModel):
    question_en = models.CharField(max_length=255, verbose_name="Question (English)")
    question_ar = models.CharField(max_length=255, verbose_name="Question (Arabic)")
    answer_en = models.TextField(verbose_name="Answer (English)")
    answer_ar = models.TextField(verbose_name="Answer (Arabic)")

    class Meta:
        verbose_name = "FAQ"
        verbose_name_plural = "FAQs"

    def __str__(self):
        return self.question_en
