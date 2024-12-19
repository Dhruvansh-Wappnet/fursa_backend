from __future__ import annotations

from django.urls import include
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import LoginViewSet
from .views import ProfilePictureUpdateViewSet
from .views import RegistrationViewSet
from .views import UserProfileViewSet

router = DefaultRouter()
router.register(r"", LoginViewSet, basename="login")
router.register(r"register", RegistrationViewSet, basename="register")
router.register(r"profile-picture", ProfilePictureUpdateViewSet, basename="profile-picture")

router.register(r"profile", UserProfileViewSet, basename="user-profile")

urlpatterns = [
    path("", include(router.urls)),
]
