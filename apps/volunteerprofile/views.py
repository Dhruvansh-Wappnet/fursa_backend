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

from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework.status import HTTP_200_OK
from rest_framework.status import HTTP_400_BAD_REQUEST
from rest_framework.status import HTTP_403_FORBIDDEN
from rest_framework.views import APIView

from .serializers import VolunteerProfileSerializer
from apps.authentication.models import CustomUser as User
from apps.base.response import CustomResponse


class UpdateVolunteerVerificationView(APIView):
    @swagger_auto_schema(
        request_body=VolunteerProfileSerializer,
        responses={
            200: openapi.Response(
                "Volunteer verification status updated successfully",
                VolunteerProfileSerializer,
            ),
            400: "Bad Request",
            403: "Forbidden",
        },
    )
    def post(self, request, *args, **kwargs):
        user_id = request.data.get("user_id")

        if not user_id:
            return CustomResponse(
                message="User ID is required.",
                status_code=HTTP_400_BAD_REQUEST,
            )

        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return CustomResponse(
                message="User not found.",
                status_code=HTTP_400_BAD_REQUEST,
            )

        if user.user_type != "volunteer":
            return CustomResponse(
                message="User is not a volunteer.",
                status_code=HTTP_403_FORBIDDEN,
            )

        volunteer_profile = getattr(user, "volunteer_profile", None)

        if not volunteer_profile:
            return CustomResponse(
                message="Volunteer profile not found.",
                status_code=HTTP_400_BAD_REQUEST,
            )

        serializer = VolunteerProfileSerializer(
            volunteer_profile, data=request.data, partial=True
        )

        if serializer.is_valid():
            serializer.save()
            return CustomResponse(
                data=serializer.data,
                message="Volunteer verification status updated successfully.",
                status_code=HTTP_200_OK,
            )

        return CustomResponse(
            message="Invalid data.",
            errors=serializer.errors,
            status_code=HTTP_400_BAD_REQUEST,
        )
