from __future__ import annotations

from django.urls import include
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import LoginViewSet
from .views import ProfilePictureUpdateViewSet
from .views import RegistrationViewSet
from .views import ResendOtpApiView
from .views import UserProfileViewSet
from .views import VerifyOtpApiView

router = DefaultRouter()
router.register(r"", LoginViewSet, basename="login")
router.register(r"register", RegistrationViewSet, basename="register")
router.register(r"profile-picture", ProfilePictureUpdateViewSet, basename="profile-picture")

router.register(r"profile", UserProfileViewSet, basename="user-profile")

urlpatterns = [
    path("", include(router.urls)),
    path("verify_otp_or_token/", VerifyOtpApiView.as_view(), name="verify_otp_or_token"),
    path("resend_otp_or_token/", ResendOtpApiView.as_view(), name="resend_otp_or_token"),
]
