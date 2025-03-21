from __future__ import annotations

from django.core.files.storage import default_storage
from rest_framework import generics
from rest_framework import status
from rest_framework.exceptions import ValidationError

from apps.base.response import CustomResponse
from apps.volunteerprofile.models import VolunteerProfile
from apps.volunteerprofile.serializers import VolunteerProfileSerializer


class VolunteerProfileView(generics.RetrieveUpdateAPIView):
    """
    API to Retrieve and Update Volunteer Profile.
    Supports:
      - GET: Retrieve profile details
      - PUT/PATCH: Update profile fields
    """

    serializer_class = VolunteerProfileSerializer

    # Define the constant message once
    PROFILE_NOT_FOUND_MESSAGE = "Volunteer profile not found."

    def get_object(self):
        """Retrieve the authenticated user's volunteer profile,
        handling missing profile errors."""
        try:
            profile = VolunteerProfile.objects.get(user=self.request.user)
            if profile.is_deleted:
                return None
            return profile
        except VolunteerProfile.DoesNotExist:
            return None

    def handle_profile_not_found(self):
        """Returns a CustomResponse for a missing volunteer profile."""
        return CustomResponse(
            message=self.PROFILE_NOT_FOUND_MESSAGE, status_code=status.HTTP_404_NOT_FOUND
        )

    def get(self, request, *args, **kwargs):
        instance = self.get_object()
        if not instance:
            return self.handle_profile_not_found()
        serializer = self.get_serializer(instance)
        return CustomResponse(
            data=serializer.data, message="Volunteer profile retrieved successfully."
        )

    def put(self, request, *args, **kwargs):
        instance = self.get_object()
        if not instance:
            return self.handle_profile_not_found()
        serializer = self.get_serializer(instance, data=request.data, partial=False)
        serializer.is_valid(raise_exception=True)  # Errors will be caught in handle_exception
        serializer.save()
        return CustomResponse(
            data=serializer.data, message="Volunteer profile updated successfully."
        )

    def patch(self, request, *args, **kwargs):
        instance = self.get_object()
        if not instance:
            return self.handle_profile_not_found()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)  # Errors will be caught in handle_exception
        serializer.save()
        return CustomResponse(
            data=serializer.data, message="Volunteer profile updated successfully."
        )

    def handle_exception(self, exc):
        """Ensure all errors are returned in CustomResponse format."""
        if isinstance(exc, ValidationError):
            return CustomResponse(
                message="Validation error occurred.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=exc.detail,  # Pass detailed field errors
            )
        return super().handle_exception(exc)  # Use DRF's default for other errors


class VolunteerQRCodeView(generics.RetrieveAPIView):
    """
    API to get the volunteer's QR code display URL and downloadable URL.
    """

    def get(self, request, *args, **kwargs):
        user = request.user

        # Check if the user has a volunteer profile
        try:
            volunteer_profile = VolunteerProfile.objects.get(user=user)
            if volunteer_profile.is_deleted:
                return CustomResponse(message="Volunteer profile not found.", status_code=404)
        except VolunteerProfile.DoesNotExist:
            return CustomResponse(message="Volunteer profile not found.", status_code=404)

        # Check if the QR code exists
        if not volunteer_profile.qr_code:
            return CustomResponse(message="QR code not generated.", status_code=400)

        # Get the QR code file path
        qr_code_path = volunteer_profile.qr_code.name

        # Ensure full_name is constructed safely
        first_name = volunteer_profile.user.first_name or ""
        last_name = volunteer_profile.user.last_name or ""
        full_name = f"{first_name} {last_name}".strip()

        # Get manual_id safely
        manual_id = getattr(volunteer_profile.user, "manual_id", None)

        try:
            qr_code_url = default_storage.url(qr_code_path)

            return CustomResponse(
                message="QR code details fetched successfully.",
                data={
                    "qr_code_url": qr_code_url,
                    "name": full_name,
                    "manual_id": manual_id,
                },
                status_code=200,
            )

        except Exception as e:
            return CustomResponse(
                message=f"Error generating signed URL: {str(e)}", status_code=500
            )
