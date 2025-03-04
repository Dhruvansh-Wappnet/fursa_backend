# from rest_framework import viewsets, permissions, authentication
# from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
# from .serializers import VolunteerProfileSerializer
# from .models import VolunteerProfile
# from apps.base.response import CustomResponse
# class VolunteerProfileViewSet(viewsets.ModelViewSet):
#     serializer_class = VolunteerProfileSerializer
#     # Even though there is no file upload here, including these parsers provides flexibility.
#     parser_classes = [MultiPartParser, FormParser, JSONParser]
#     def get_queryset(self):
#         # Limit to the volunteer profile of the current user
#         return VolunteerProfile.objects.filter(user=self.request.user)
#     def get_object(self):
#         # Retrieve (or create) the volunteer profile for the current user
#         obj, created = VolunteerProfile.objects.get_or_create(user=self.request.user)
#         return obj
#     def retrieve(self, request, *args, **kwargs):
#         instance = self.get_object()
#         serializer = self.get_serializer(instance)
#         return CustomResponse(
#             data=serializer.data,
#             message="Volunteer profile retrieved successfully",
#             status_code=200
#         )
#     def update(self, request, *args, **kwargs):
#         partial = kwargs.pop("partial", False)
#         instance = self.get_object()
#         serializer = self.get_serializer(instance, data=request.data, partial=partial)
#         serializer.is_valid(raise_exception=True)
#         serializer.save()
#         return CustomResponse(
#             data=serializer.data,
#             message="Volunteer profile updated successfully",
#             status_code=200
#         )
#     def partial_update(self, request, *args, **kwargs):
#         kwargs["partial"] = True
#         return self.update(request, *args, **kwargs)
from __future__ import annotations
