# from django.shortcuts import render
# from rest_framework import viewsets
# from rest_framework.permissions import IsAuthenticated
# from apps.authentication.models import Interest
# from apps.organizationprofile.models import OrganizerProfile
# from apps.organizationprofile.serializers import OrganizerProfileSerializer
# from apps.base.response import CustomResponse
# from apps.base.paginator import CustomPagination
# from django.db.models import Q
# class OrganizerProfileViewSet(viewsets.ModelViewSet):
#     """
#     ViewSet for handling organization profile information.
#     Allows GET and UPDATE operations.
#     """
#     permission_classes = [IsAuthenticated]
#     serializer_class = OrganizerProfileSerializer
#     pagination_class = CustomPagination
#     def get_object(self):
#         return OrganizerProfile.objects.get(user=self.request.user)
#     def list(self, request, *args, **kwargs):
#         queryset = self.filter_queryset(self.get_queryset())
#         page = self.paginate_queryset(queryset)
#         if page is not None:
#             serializer = self.get_serializer(page, many=True)
#             return self.get_paginated_response(serializer.data)
#         serializer = self.get_serializer(queryset, many=True)
#         return CustomResponse(data=serializer.data, message="Data retrieved successfully")
#     def update(self, request, *args, **kwargs):
#         """
#         Handle updates to the organizer's profile.
#         """
#         response = super().update(request, *args, **kwargs)
#         return CustomResponse(data=response.data, message="Profile updated successfully")
#     def partial_update(self, request, *args, **kwargs):
#         """
#         Handle partial updates to the organizer's profile.
#         """
#         response = super().partial_update(request, *args, **kwargs)
#         return CustomResponse(data=response.data, message="Profile partially updated successfully")
# # Create your views here.
from __future__ import annotations
