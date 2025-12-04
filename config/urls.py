"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from __future__ import annotations

from django.contrib import admin
from django.urls import include
from django.urls import path
from django.urls import re_path
from drf_yasg import openapi
from drf_yasg.views import get_schema_view
from rest_framework import permissions

from apps.base.views import health_check

schema_view = get_schema_view(
    openapi.Info(
        title="Basic Auth",
        default_version="v1",
        description="API documentation",
        terms_of_service="https://www.google.com/policies/terms/",
        contact=openapi.Contact(email="contact@yourproject.local"),
        license=openapi.License(name="BSD License"),
    ),
    public=True,
    permission_classes=(permissions.AllowAny,),
)

urlpatterns = [
    path("health/", health_check, name="health_check"),
    re_path(
        r"^swagger(?P<format>\.json|\.yaml)$",
        schema_view.without_ui(cache_timeout=0),
        name="schema-json",
    ),
    path(
        "swagger/",
        schema_view.with_ui("swagger", cache_timeout=0),
        name="schema-swagger-ui",
    ),
    path("redoc/", schema_view.with_ui("redoc", cache_timeout=0), name="schema-redoc"),
    path("api/", include("apps.authentication.urls")),
    path("api/", include("apps.base.urls")),
    path("api/", include("apps.volunteerprofile.urls")),
    path("api/", include("apps.organizationprofile.urls")),
    path("api/", include("apps.notification.urls")),
    path("api/", include("apps.sponsors.urls")),
    path("api/", include("apps.opportunity.urls")),
    path("api/", include("apps.faq.urls")),
    path("api/", include("apps.contactUs.urls")),
    path("api/", include("apps.community.urls")),
    path("api/", include("apps.event.urls")),
    path("api/", include("apps.my_calendar.urls")),
    path("api/", include("apps.fursa_friend.urls")),
    path("api/", include("apps.email_template.urls")),
    path("admin/", admin.site.urls),
]
