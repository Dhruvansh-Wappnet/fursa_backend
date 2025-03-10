from __future__ import annotations

from django.core.exceptions import ObjectDoesNotExist
from rest_framework import generics
from rest_framework import status
from rest_framework.views import exception_handler

from apps.base.response import CustomResponse
from apps.organizationprofile.serializers import OrganizerProfileSerializer


class OrganizerProfileView(generics.RetrieveUpdateAPIView):
    """
    API to Retrieve and Update Organizer Profile.
    - `GET`: Retrieve profile (Includes existing documents)
    - `PUT/PATCH`: Update profile + Upload new documents
    """

    serializer_class = OrganizerProfileSerializer
    PROFILE_NOT_FOUND_MESSAGE = "Organizer profile not found."
    # parser_classes = (parsers.MultiPartParser, parsers.FormParser)  # Allows file uploads

    def get_object(self):
        """Retrieve the authenticated user's organizer profile."""
        try:
            return self.request.user.organizer_profile
        except ObjectDoesNotExist:
            return None

    def handle_profile_not_found(self):
        """Returns a 404 response for missing organizer profile."""
        return CustomResponse(
            message=self.PROFILE_NOT_FOUND_MESSAGE, status_code=status.HTTP_404_NOT_FOUND
        )

    def get(self, request, *args, **kwargs):
        """Retrieve Organizer Profile"""
        instance = self.get_object()
        if not instance:
            return self.handle_profile_not_found()

        serializer = self.get_serializer(instance)
        return CustomResponse(
            data=serializer.data, message="Organizer profile retrieved successfully."
        )

    def put(self, request, *args, **kwargs):
        """Update Organizer Profile (Full Update)"""
        instance = self.get_object()
        if not instance:
            return self.handle_profile_not_found()

        serializer = self.get_serializer(instance, data=request.data, partial=False)
        if serializer.is_valid():
            serializer.save()
            return CustomResponse(
                data=serializer.data, message="Organizer profile updated successfully."
            )
        return CustomResponse(
            message="Validation error occurred.",
            errors=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    def patch(self, request, *args, **kwargs):
        """Update Organizer Profile (Partial Update)"""
        instance = self.get_object()
        if not instance:
            return self.handle_profile_not_found()

        serializer = self.get_serializer(instance, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return CustomResponse(
                data=serializer.data, message="Organizer profile updated successfully."
            )
        return CustomResponse(
            message="Validation error occurred.",
            errors=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    def handle_exception(self, exc):
        """Custom exception handling to return errors in CustomResponse format."""
        response = exception_handler(exc, self.get_exception_handler_context())
        if response is not None:
            return CustomResponse(
                message="An error occurred.",
                errors=response.data,
                status_code=response.status_code,
            )
        return super().handle_exception(exc)
