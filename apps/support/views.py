from __future__ import annotations

from rest_framework import status
from rest_framework import viewsets
from rest_framework.response import Response

from .models import ContactFormSubmission
from .serializers import ContactFormSubmissionSerializer
from apps.authentication.constants import UserType as ut


# Create your views here.
class ContactFormSubmissionViewSet(viewsets.ModelViewSet):
    queryset = ContactFormSubmission.objects.all()
    serializer_class = ContactFormSubmissionSerializer

    def perform_create(self, serializer):
        """
        Save the contact form submission data and send a success response.
        """
        # Save the contact form submission with the user information
        serializer.save(user=self.request.user)

    def create(self, request, *args, **kwargs):
        """
        Handle the contact form submission and return a success message to the user.
        """
        # Ensure the user type is either 'volunteer' or 'organization'
        if request.user.user_type not in [ut.VOLUNTEERS, ut.ORGANIZATIONS]:
            return Response(
                {"detail": "You do not have permission to submit the contact form."},
                status=status.HTTP_403_FORBIDDEN,
            )

        # Proceed if the user type is allowed
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            self.perform_create(serializer)

            # Return success response with a message
            return Response(
                {"message": "Thank you for contacting us. We'll get back to you soon."},
                status=status.HTTP_201_CREATED,
            )
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
