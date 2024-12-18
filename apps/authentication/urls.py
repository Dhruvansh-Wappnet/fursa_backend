from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import RegistrationViewSet, LoginViewSet

router = DefaultRouter()
router.register(r"", LoginViewSet, basename="login")
router.register(r"register", RegistrationViewSet, basename="register")

urlpatterns = [
    path("", include(router.urls)),
]
