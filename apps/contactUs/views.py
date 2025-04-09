from __future__ import annotations

import logging

from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.permissions import AllowAny

from .models import ContactUsModel
from .serializers import ContactUsSerializer
from apps.authentication.utils import send_contact_us_mail  # Import the new function
from apps.base.paginator import CustomPagination
from apps.base.response import CustomResponse

logger = logging.getLogger(__name__)


# Contact Us View
def contact_us_view(request):
    """Render and handle the Contact Us form."""
    if request.method == "POST":
        serializer = ContactUsSerializer(data=request.POST)
        if serializer.is_valid():
            contact = serializer.save()
            logger.info(f"Sending contact us email for {contact.email}")
            send_contact_us_mail(contact)  # Use the new utils function
            return JsonResponse({"success": True})
        else:
            return JsonResponse({"success": False, "error": serializer.errors}, status=400)
    return render(request, "authentication/contact_us_form.html")


class ContactUsViewSet(viewsets.ModelViewSet):
    """ContactUs CRUD operations with soft delete, bilingual support, and pagination."""

    permission_classes = [AllowAny]
    serializer_class = ContactUsSerializer
    pagination_class = CustomPagination

    def get_queryset(self):
        return ContactUsModel.objects.filter(is_deleted=False)

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            paginated_response = self.paginator.get_paginated_response(serializer.data)
            return CustomResponse(
                data=paginated_response.data, message="Data retrieved successfully"
            )
        serializer = self.get_serializer(queryset, many=True)
        return CustomResponse(data=serializer.data, message="Data retrieved successfully")

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return CustomResponse(data=serializer.data, message="Record retrieved successfully")

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        contact = serializer.save()

        logger.info(f"Sending contact us email for {contact.email}")
        send_contact_us_mail(contact)  # Use the new utils function

        return CustomResponse(
            data=serializer.data, message="Record created successfully", status_code=201
        )

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return CustomResponse(data=serializer.data, message="Record updated successfully")

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return CustomResponse(
            data=serializer.data, message="Record partially updated successfully"
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.is_deleted = True
        instance.deleted_at = timezone.now()
        instance.save()
        return CustomResponse(message="Record soft deleted successfully", status_code=204)
