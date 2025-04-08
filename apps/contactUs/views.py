from __future__ import annotations

import logging

from django.utils import timezone
from rest_framework import viewsets
from rest_framework.permissions import AllowAny

from .models import ContactUsModel
from .serializers import ContactUsSerializer
from apps.authentication.models import CustomUser as User
from apps.authentication.tasks import send_email_task
from apps.base.paginator import CustomPagination
from apps.base.response import CustomResponse

# Set up logging
logger = logging.getLogger(__name__)


class ContactUsViewSet(viewsets.ModelViewSet):
    """ContactUs CRUD operations with soft delete, bilingual support, and pagination."""

    permission_classes = [AllowAny]
    serializer_class = ContactUsSerializer
    pagination_class = CustomPagination

    def get_queryset(self):
        """Return only active (non-deleted) records."""
        return ContactUsModel.objects.filter(is_deleted=False)

    def list(self, request, *args, **kwargs):
        """List all contact records with pagination."""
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
        """Retrieve a single contact record."""
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return CustomResponse(data=serializer.data, message="Record retrieved successfully")

    def create(self, request, *args, **kwargs):
        """Create a new contact record with translation and notify superusers."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        contact = serializer.save()

        # Fetch all superuser emails
        admin_emails = list(
            User.objects.filter(is_superuser=True).values_list("email", flat=True)
        )

        if admin_emails:
            subject = "New Contact Us Submission"

            # Conditional message based on primary_language
            if contact.primary_language == "en":
                plain_message = f"""
                Name: {contact.name_en or 'N/A'}
                Email: {contact.email}
                Message: {contact.message_en or 'N/A'}
                Primary Language: {contact.primary_language}
                """
            else:  # Assuming 'ar' for Arabic
                plain_message = f"""
                Name: {contact.name_ar or 'N/A'}
                Email: {contact.email}
                Message: {contact.message_ar or 'N/A'}
                Primary Language: {contact.primary_language}
                """

            # Send email asynchronously with reply_to
            send_email_task.delay(
                subject=subject,
                plain_message=plain_message,
                recipient_list=admin_emails,
                reply_to=[contact.email],
            )

        return CustomResponse(
            data=serializer.data, message="Record created successfully", status_code=201
        )

    def update(self, request, *args, **kwargs):
        """Update an existing contact record with translation."""
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return CustomResponse(data=serializer.data, message="Record updated successfully")

    def partial_update(self, request, *args, **kwargs):
        """Partially update a contact record with translation."""
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return CustomResponse(
            data=serializer.data, message="Record partially updated successfully"
        )

    def destroy(self, request, *args, **kwargs):
        """Soft delete a record."""
        instance = self.get_object()
        instance.is_deleted = True
        instance.deleted_at = timezone.now()
        instance.save()
        return CustomResponse(message="Record soft deleted successfully", status_code=204)
