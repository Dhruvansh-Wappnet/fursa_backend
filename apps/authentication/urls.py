from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import RegistrationViewSet, LoginViewSet, UserProfileViewSet

router = DefaultRouter()
router.register(r"", LoginViewSet, basename="login")
router.register(r"register", RegistrationViewSet, basename="register")
router.register(r"profile", UserProfileViewSet, basename="user-profile")

urlpatterns = [
    path("", include(router.urls)),
]
