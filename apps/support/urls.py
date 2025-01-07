from __future__ import annotations

from django.urls import include
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import ContactFormSubmissionViewSet

router = DefaultRouter()
router.register(
    r"contact-submissions", ContactFormSubmissionViewSet, basename="contact-submission"
)

urlpatterns = [
    path("", include(router.urls)),
]
