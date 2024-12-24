from __future__ import annotations

from rest_framework.viewsets import ModelViewSet

from .models import Organization
from .serializers import OrganizationSerializer


class OrganizationViewSet(ModelViewSet):
    """
    A viewset for viewing and editing organization instances.
    """

    queryset = Organization.objects.all()
    serializer_class = OrganizationSerializer

    def get_queryset(self):
        """
        Optionally filter the organizations based on the logged-in user.
        """
        user = self.request.user
        # Example: Return only organizations created by the logged-in user
        return self.queryset.filter(creator=user)

    def perform_create(self, serializer):
        """
        Assign the logged-in user as the creator of the organization.
        """
        serializer.save(creator=self.request.user)
