from __future__ import annotations

from django.urls import include
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import AccountInfoView
from .views import CheckUserAPIView
from .views import LinkedInCallbackView
from .views import LoginViewSet
from .views import PublicProfileView
from .views import RegistrationViewSet
from .views import ResendOtpApiView
from .views import SocialAuthAPIView
from .views import VerifyOtpApiView

# from apps.authentication.views import InterestViewSet

router = DefaultRouter()
router.register(r"", LoginViewSet, basename="login")
router.register(r"register", RegistrationViewSet, basename="register")
# router.register(r"interests", InterestViewSet, basename="interest")

urlpatterns = [
    path("", include(router.urls)),
    path("social-auth/", SocialAuthAPIView.as_view(), name="social-auth"),
    path("account/", AccountInfoView.as_view(), name="account-info"),
    path("verify_otp_or_token/", VerifyOtpApiView.as_view(), name="verify_otp_or_token"),
    path("resend_otp_or_token/", ResendOtpApiView.as_view(), name="resend_otp_or_token"),
    path("check-user/", CheckUserAPIView.as_view(), name="check-user"),
    path("linkedin/callback/", LinkedInCallbackView.as_view(), name="linkedin-callback"),
    path("public-profile/<int:user_id>/", PublicProfileView.as_view(), name="public-profile"),
]
