from __future__ import annotations

import os
from datetime import datetime
from io import BytesIO

import openpyxl
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import models
from django.db.models import Q
from django.db.models import Sum
from django.db.models.functions import Concat
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import generics
from rest_framework import permissions
from rest_framework import serializers
from rest_framework import status
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from .constants import AttendanceStatusChoices
from .constants import OpportunityStatusChoices
from .models import FeedbackLike
from .models import LearnServeOpportunity
from .models import LearnServeOpportunityAssignment
from .models import LearnServeOpportunityRegistration
from .models import LearnServeOpportuntiyTimeSlot
from .models import OpportunityFeedback
from .models import VolunteerOpportunity
from .models import VolunteerOpportunityAssignment
from .models import VolunteerOpportunityAttendance
from .models import VolunteerOpportunityRegistration
from .models import VolunteerOpportunityRole
from .models import VolunteerOpportunityTeam
from .serializers import calculate_age
from .serializers import FeedbackLikeSerializer
from .serializers import fetch_location_from_google_api
from .serializers import LearnServeOpportunityListRegistrationSerializer
from .serializers import LearnServeOpportunityRegistrationSerializer
from .serializers import LearnServeOpportunitySerializer
from .serializers import LearnServeOpportunityTimeSlotSerializer
from .serializers import OpportunityFeedbackSerializer
from .serializers import UpdateAttendanceSerializer
from .serializers import VolunteerOpportunityAttendanceSerializer
from .serializers import VolunteerOpportunityRegistrationSerializer
from .serializers import VolunteerOpportunityRoleSerializer
from .serializers import VolunteerOpportunitySerializer
from .serializers import VolunteerOpportunityTeamSerializer
from apps.base.paginator import CustomPagination
from apps.base.response import CustomResponse
from apps.organizationprofile.constants import OrganizationStatusChoices
from apps.volunteerprofile.models import VolunteerProfile

# from rest_framework.response import Response


class LearnServeOpportunityViewSet(viewsets.ModelViewSet):
    """
    A viewset for viewing and editing LearnServeOpportunity instances.
    """

    serializer_class = LearnServeOpportunitySerializer
    queryset = LearnServeOpportunity.objects.all()
    permission_classes = [permissions.AllowAny]
    pagination_class = CustomPagination

    def get_queryset(self):
        """
        Optionally restricts the returned opportunities by query parameters and authentication:
        - If authenticated, filter by created_by=user and apply query params.
        - If not authenticated, return all opportunities with query params applied.
        """
        queryset = self.queryset.filter(approval_status="approved")

        # Apply filters
        start_date = self.request.query_params.get("start_date")
        end_date = self.request.query_params.get("end_date")
        opportunity_type = self.request.query_params.get("type")
        tags = self.request.query_params.getlist("tags")

        if start_date:
            queryset = queryset.filter(start_date__gte=start_date)
        if end_date:
            queryset = queryset.filter(end_date__lte=end_date)
        if opportunity_type:
            queryset = queryset.filter(_learning_type__name__icontains=opportunity_type)
        if tags:
            queryset = queryset.filter(
                Q(interests__name_en__in=tags) | Q(interests__name_ar__in=tags)
            ).distinct()

        return queryset

    def perform_create(self, serializer):
        """
        Set the created_by field to the current user during creation.
        """
        latitude = self.request.data.get("latitude")
        longitude = self.request.data.get("longitude")
        if latitude and longitude:
            location_en, location_ar = fetch_location_from_google_api(latitude, longitude)
            serializer.save(
                created_by=self.request.user,
                location_en=location_en,
                location_ar=location_ar,
            )
        else:
            serializer.save(created_by=self.request.user)

    def perform_update(self, serializer):
        """
        Ensure only the creator or staff can update the opportunity.
        """
        latitude = self.request.data.get("latitude")
        longitude = self.request.data.get("longitude")
        if latitude and longitude:
            location_en, location_ar = fetch_location_from_google_api(latitude, longitude)
            serializer.save(location_en=location_en, location_ar=location_ar)
        else:
            serializer.save()

    def perform_destroy(self, instance):
        """
        Ensure only the creator or staff can delete the opportunity.
        """
        if instance.created_by != self.request.user and not self.request.user.is_staff:
            self.permission_denied(
                self.request, message="You do not have permission to delete this opportunity."
            )
        instance.delete()

    def list(self, request, *args, **kwargs):
        """
        Custom list method to return all opportunities, with pagination.
        """
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return CustomResponse(
            data=serializer.data,
            message="Opportunities retrieved successfully",
            status_code=status.HTTP_200_OK,
        )

    def retrieve(self, request, *args, **kwargs):
        """
        Custom retrieve method to match your desired response format.
        """
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return CustomResponse(
            data=serializer.data,
            message="Opportunity retrieved successfully",
            status_code=status.HTTP_200_OK,
        )

    def create(self, request, *args, **kwargs):
        """
        Custom create method using CustomResponse.
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        return CustomResponse(
            data=serializer.data,
            message="Opportunity created successfully",
            status_code=status.HTTP_201_CREATED,
            headers=headers,
        )

    def update(self, request, *args, **kwargs):
        """
        Custom update method using CustomResponse.
        """
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return CustomResponse(
            data=serializer.data,
            message="Opportunity updated successfully",
            status_code=status.HTTP_200_OK,
        )

    def destroy(self, request, *args, **kwargs):
        """
        Custom destroy method using CustomResponse.
        """
        instance = self.get_object()
        self.perform_destroy(instance)
        return CustomResponse(
            data=None,
            message="Opportunity deleted successfully",
            status_code=status.HTTP_204_NO_CONTENT,
        )

    @action(detail=False, methods=["get"], permission_classes=[permissions.IsAuthenticated])
    def my_opportunities(self, request):
        """
        Custom action to get all opportunities created by the current user.
        """
        queryset = self.queryset.filter(created_by=request.user)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return CustomResponse(
            data=serializer.data,
            message="Your opportunities retrieved successfully",
            status_code=status.HTTP_200_OK,
        )


# List opportunities with filtering and pagination
class ListOpportunities(APIView):
    permission_classes = [AllowAny]
    pagination_class = CustomPagination

    def get(self, request):
        if request.user.is_authenticated:
            opportunities = VolunteerOpportunity.objects.filter(
                created_by=request.user
            ).order_by("-created_at")
        else:
            opportunities = VolunteerOpportunity.objects.filter(
                is_public=True, approval_status="approved"
            ).order_by("-created_at")

        # Apply filters (unchanged)
        search = request.query_params.get("search")
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")
        if search:
            opportunities = opportunities.filter(
                Q(title_en__icontains=search) | Q(title_ar__icontains=search)
            )
        if start_date:
            opportunities = opportunities.filter(start_date__gte=start_date)
        if end_date:
            opportunities = opportunities.filter(end_date__lte=end_date)

        min_hours = request.query_params.get("min_hours")
        max_hours = request.query_params.get("max_hours")
        if min_hours:
            opportunities = opportunities.filter(volunteer_hours_per_day__gte=float(min_hours))
        if max_hours:
            opportunities = opportunities.filter(volunteer_hours_per_day__lte=float(max_hours))

        tags = request.query_params.getlist("tags")
        if tags:
            opportunities = opportunities.filter(
                Q(interests__name_en__in=tags) | Q(interests__name_ar__in=tags)
            ).distinct()

        opportunity_status = request.query_params.get("status")
        if opportunity_status:
            if opportunity_status in [
                choice[0] for choice in OpportunityStatusChoices.choices
            ]:
                opportunities = opportunities.filter(opportunity_status=opportunity_status)
            else:
                return CustomResponse(
                    message=f"Invalid status value: {opportunity_status}. Valid options are: {', '.join([choice[0] for choice in OpportunityStatusChoices.choices])}",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

        paginator = self.pagination_class()
        try:
            page = paginator.paginate_queryset(opportunities, request, view=self)
            serializer = VolunteerOpportunitySerializer(
                page, many=True, context={"request": request}
            )
            return paginator.get_paginated_response(serializer.data)
        except Exception as e:
            serializer = VolunteerOpportunitySerializer(
                opportunities, many=True, context={"request": request}
            )
            return CustomResponse(
                data=serializer.data,
                message=f"Data retrieved successfully (pagination skipped due to: {str(e)})",
                status_code=status.HTTP_200_OK,
            )


class GetOpportunityDetails(APIView):
    permission_classes = [AllowAny]

    def get(self, request, opportunity_id):
        try:
            opportunity = VolunteerOpportunity.objects.get(id=opportunity_id)
            # user_id = (
            #     request.query_params.get("user_id")
            #     if not request.user.is_authenticated
            #     else str(request.user.id)
            # )

            # Handle private opportunity access
            # remove the logic of handle private opportunity access

            # if not opportunity.is_public:
            #     if not user_id:
            #         return CustomResponse(
            #             message="This is a private opportunity. User ID is required.",
            #             status_code=status.HTTP_403_FORBIDDEN,
            #             errors={
            #                 "redirect_url": f"{settings.FRONTEND_LOGIN_URL}?opportunity_id={opportunity_id}&status=login_required"
            #             },
            #         )

            #     if request.user.is_authenticated and str(opportunity.created_by.id) == user_id:
            #         serializer = VolunteerOpportunitySerializer(
            #             opportunity, context={"request": request}
            #         )
            #         return CustomResponse(
            #             data=serializer.data,
            #             message="Opportunity details retrieved successfully",
            #             status_code=status.HTTP_200_OK,
            #         )

            #     registered_opportunities = request.session.get("registered_opportunities", [])
            #     if opportunity_id in registered_opportunities:
            #         serializer = VolunteerOpportunitySerializer(
            #             opportunity, context={"request": request}
            #         )
            #         return CustomResponse(
            #             data=serializer.data,
            #             message="Opportunity details retrieved successfully",
            #             status_code=status.HTTP_200_OK,
            #         )

            # token = request.query_params.get("token")
            # session_token_key = f"registration_token_{opportunity_id}"
            # stored_token = request.session.get(session_token_key)
            # if token and stored_token and token == stored_token:
            #     serializer = VolunteerOpportunitySerializer(
            #         opportunity, context={"request": request}
            #     )
            #     return CustomResponse(
            #         data=serializer.data,
            #         message="Opportunity details retrieved successfully",
            #         status_code=status.HTTP_200_OK,
            #     )

            # return CustomResponse(
            #     message="You are not authorized to view this private opportunity.",
            #     status_code=status.HTTP_403_FORBIDDEN,
            #     errors={
            #         "redirect_url": f"{settings.FRONTEND_LOGIN_URL}?opportunity_id={opportunity_id}&status=unauthorized"
            #     },
            # )

            serializer = VolunteerOpportunitySerializer(
                opportunity, context={"request": request}
            )
            return CustomResponse(
                data=serializer.data,
                message="Opportunity details retrieved successfully",
                status_code=status.HTTP_200_OK,
            )

        except VolunteerOpportunity.DoesNotExist:
            return CustomResponse(
                message="Opportunity not found", status_code=status.HTTP_404_NOT_FOUND
            )


class OpportunityViewSet(viewsets.ModelViewSet):
    serializer_class = VolunteerOpportunitySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return VolunteerOpportunity.objects.filter(created_by=self.request.user)

    def perform_create(self, serializer):
        latitude = self.request.data.get("latitude")
        longitude = self.request.data.get("longitude")
        if latitude and longitude:
            location_en, location_ar = fetch_location_from_google_api(latitude, longitude)
            serializer.save(
                created_by=self.request.user,
                location_en=location_en,
                location_ar=location_ar,
            )
        else:
            serializer.save(created_by=self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return CustomResponse(
            data=serializer.data,
            message="Opportunity created successfully",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        latitude = self.request.data.get("latitude")
        longitude = self.request.data.get("longitude")
        serializer = self.get_serializer(
            instance, data=request.data, partial=partial, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        if latitude and longitude:
            location_en, location_ar = fetch_location_from_google_api(latitude, longitude)
            serializer.save(location_en=location_en, location_ar=location_ar)
        else:
            serializer.save()
        return CustomResponse(
            data=serializer.data,
            message="Opportunity updated successfully",
            status_code=status.HTTP_200_OK,
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        self.perform_destroy(instance)
        return CustomResponse(
            message="Opportunity deleted successfully",
            status_code=status.HTTP_204_NO_CONTENT,
        )


class VolunteerOpportunityRoleViewSet(viewsets.ModelViewSet):
    serializer_class = VolunteerOpportunityRoleSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = VolunteerOpportunityRole.objects.filter(is_deleted=False)
    # Add pagination class
    pagination_class = CustomPagination

    def get_queryset(self):
        queryset = self.queryset
        opportunity_id = self.request.query_params.get("opportunity_id")
        if opportunity_id:
            queryset = queryset.filter(opportunity__id=opportunity_id)
        return queryset

    def perform_create(self, serializer):
        opportunity = serializer.validated_data["opportunity"]
        if opportunity.created_by != self.request.user and not self.request.user.is_staff:
            self.permission_denied(
                self.request,
                message="You can only create roles for opportunities you created.",
            )
        serializer.save()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return CustomResponse(
            data=serializer.data,
            message="Role created successfully",
            status_code=status.HTTP_201_CREATED,
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return CustomResponse(
            data=serializer.data,
            message="Role retrieved successfully",
            status_code=status.HTTP_200_OK,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        if instance.opportunity.created_by != request.user and not request.user.is_staff:
            self.permission_denied(
                request, message="You can only edit roles for opportunities you created."
            )
        serializer = self.get_serializer(
            instance, data=request.data, partial=partial, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return CustomResponse(
            data=serializer.data,
            message="Role updated successfully",
            status_code=status.HTTP_200_OK,
        )

    def perform_update(self, serializer):
        serializer.save()

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.opportunity.created_by.id != request.user.id and not request.user.is_staff:
            self.permission_denied(
                request, message="You can only delete roles for opportunities you created."
            )
        instance.is_deleted = True
        instance.deleted_at = timezone.now()
        instance.save()
        return CustomResponse(
            message="Role soft deleted successfully",
            status_code=status.HTTP_204_NO_CONTENT,
        )

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        # Apply pagination
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        # Fallback for when pagination is not applied
        serializer = self.get_serializer(queryset, many=True)
        return CustomResponse(
            data=serializer.data,
            message="Roles retrieved successfully",
            status_code=status.HTTP_200_OK,
        )


class VolunteerOpportunityRegistrationViewSet(viewsets.ModelViewSet):
    serializer_class = VolunteerOpportunityRegistrationSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = VolunteerOpportunityRegistration.objects.filter(is_deleted=False)
    pagination_class = CustomPagination

    def get_queryset(self):
        queryset = self.queryset.select_related(
            "user", "assignments__role", "assignments__team"
        )
        opportunity_id = self.request.query_params.get("opportunity_id")
        if opportunity_id:
            queryset = queryset.filter(opportunity_id=opportunity_id)

        # Use role_id and team_id filters - support for multiple values
        role_ids = self.request.query_params.getlist("role_id")
        team_ids = self.request.query_params.getlist("team_id")

        if role_ids:
            queryset = queryset.filter(assignments__role_id__in=role_ids)
        if team_ids:
            queryset = queryset.filter(assignments__team_id__in=team_ids)

        # Search filters for email and name
        search = self.request.query_params.get("search")

        if search:
            queryset = queryset.filter(
                Q(user__email__icontains=search)
                | Q(user__first_name__icontains=search)
                | Q(user__last_name__icontains=search)
            )

        return queryset.distinct()

    def create(self, request, *args, **kwargs):
        opportunity_id = request.data.get("opportunity_id")
        role_id = request.data.get("role_id", None)
        team_id = request.data.get("team_id", None)
        organization_id = request.data.get("organization_id", None)

        if organization_id:
            request.user.organization_id = organization_id
            request.user.save()

        if not opportunity_id:
            return CustomResponse(
                message="Opportunity ID is required to register.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            opportunity = VolunteerOpportunity.objects.get(id=opportunity_id)
        except VolunteerOpportunity.DoesNotExist:
            return CustomResponse(
                message=f"Opportunity with ID {opportunity_id} does not exist.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        # Validate role if provided
        role = None
        if role_id:
            try:
                role = VolunteerOpportunityRole.objects.get(id=role_id)
                if role.opportunity != opportunity:
                    return CustomResponse(
                        message=f"Role with ID {role_id} does not belong to opportunity with ID {opportunity_id}.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )
                assigned_users_for_role = VolunteerOpportunityAssignment.objects.filter(
                    registration__opportunity=opportunity, role=role, is_deleted=False
                ).count()
                if assigned_users_for_role >= role.participants_needed:
                    return CustomResponse(
                        message=f"The role with ID {role_id} has no remaining slots available.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )
            except VolunteerOpportunityRole.DoesNotExist:
                return CustomResponse(
                    message=f"Role with ID {role_id} does not exist.",
                    status_code=status.HTTP_404_NOT_FOUND,
                )

        # Validate team if provided
        team = None
        if team_id:
            try:
                team = VolunteerOpportunityTeam.objects.get(id=team_id)
                if team.opportunity != opportunity:
                    return CustomResponse(
                        message=f"Team with ID {team_id} does not belong to opportunity with ID {opportunity_id}.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )
            except VolunteerOpportunityTeam.DoesNotExist:
                return CustomResponse(
                    message=f"Team with ID {team_id} does not exist.",
                    status_code=status.HTTP_404_NOT_FOUND,
                )

        # Calculate user's age from birth_year
        user_age = calculate_age(request.user.birth_year)
        if user_age is None:
            return CustomResponse(
                message="Please provide your birth year to check age eligibility.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Get the required age from the opportunity
        required_age = opportunity.age
        if required_age is None:
            return CustomResponse(
                message="Required age for this opportunity is not specified.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Check if user's age meets the required age
        if user_age < required_age:
            return CustomResponse(
                message=f"User age ({user_age}) is below the required age ({required_age}) for this opportunity.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Age requirement met, proceed with registration
        serializer = self.get_serializer(
            data={"opportunity": opportunity_id}, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        registration = serializer.save()

        # Create assignment if role_id or team_id is provided
        assignment = None
        if role or team:
            assignment = VolunteerOpportunityAssignment.objects.create(
                registration=registration, role=role, team=team
            )

        total_required = opportunity.participants_needed
        total_assigned = VolunteerOpportunityRegistration.objects.filter(
            opportunity=opportunity, is_deleted=False
        ).count()
        remaining_slots = max(0, total_required - total_assigned)
        response_serializer = self.get_serializer(registration)

        return CustomResponse(
            data={
                "registration": response_serializer.data,
                "assignment_id": assignment.id if assignment else None,
                "remaining_slots": remaining_slots,
                "user_age": user_age,
                "required_age": required_age,
                "meets_age_requirement": True,  # Since we already validated, this is true
            },
            message="Successfully registered for the opportunity.",
            status_code=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=["patch"], url_path="")
    def update_assignment(self, request, *args, **kwargs):
        registration_id = request.data.get("registration")
        role_id = request.data.get("role", None)
        team_id = request.data.get("team", None)

        if not registration_id:
            return CustomResponse(
                message="Registration ID is required to update an assignment.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            registration = VolunteerOpportunityRegistration.objects.get(
                id=registration_id, is_deleted=False, opportunity__is_deleted=False
            )
            opportunity = registration.opportunity
            if opportunity.created_by != request.user:
                return CustomResponse(
                    message="You can only update assignments for opportunities you created.",
                    status_code=status.HTTP_403_FORBIDDEN,
                )
        except VolunteerOpportunityRegistration.DoesNotExist:
            return CustomResponse(
                message=f"Registration with ID {registration_id} does not exist or has been deleted.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        # Validate role if provided
        role = None
        if role_id:
            try:
                role = VolunteerOpportunityRole.objects.get(id=role_id)
                if role.opportunity != opportunity:
                    return CustomResponse(
                        message=f"Role with ID {role_id} does not belong to the opportunity with ID {opportunity.id} associated with this registration.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )
                assigned_users_for_role = VolunteerOpportunityAssignment.objects.filter(
                    registration__opportunity=opportunity, role=role, is_deleted=False
                ).count()
                if assigned_users_for_role >= role.participants_needed:
                    return CustomResponse(
                        message=f"The role with ID {role_id} has no remaining slots available.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )
            except VolunteerOpportunityRole.DoesNotExist:
                return CustomResponse(
                    message=f"Role with ID {role_id} does not exist.",
                    status_code=status.HTTP_404_NOT_FOUND,
                )

        # Validate team if provided
        team = None
        if team_id:
            try:
                team = VolunteerOpportunityTeam.objects.get(id=team_id)
                if team.opportunity != opportunity:
                    return CustomResponse(
                        message=f"Team with ID {team_id} does not belong to the opportunity with ID {opportunity.id} associated with this registration.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )
            except VolunteerOpportunityTeam.DoesNotExist:
                return CustomResponse(
                    message=f"Team with ID {team_id} does not exist.",
                    status_code=status.HTTP_404_NOT_FOUND,
                )

        # Update or create assignment
        assignment, created = VolunteerOpportunityAssignment.objects.get_or_create(
            registration=registration, is_deleted=False, defaults={"role": role, "team": team}
        )
        if not created:
            if role_id is not None:
                assignment.role = role
            if team_id is not None:
                assignment.team = team
            assignment.save()

        response_serializer = self.get_serializer(registration)
        return CustomResponse(
            data={"registration": response_serializer.data, "assignment_id": assignment.id},
            message="Assignment updated successfully"
            if not created
            else "Assignment created successfully",
            status_code=status.HTTP_200_OK if not created else status.HTTP_201_CREATED,
        )

    def perform_create(self, serializer):
        serializer.save()

    def list(self, request, *args, **kwargs):
        user = request.user
        opportunity_id = self.request.query_params.get("opportunity_id")
        download = (
            self.request.query_params.get("download", "false").lower() == "true"
        )  # Check for download flag

        if not opportunity_id:
            return CustomResponse(
                message="Opportunity ID is required to list registrations.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Get the filtered queryset with all applied filters
        queryset = self.filter_queryset(self.get_queryset())
        if not queryset.exists():
            if not download:
                return CustomResponse(
                    data=[],
                    message="No registrations found for this opportunity.",
                    status_code=status.HTTP_200_OK,
                    meta={
                        "pagination": {
                            "page": 1,
                            "limit": self.paginator.get_page_size(request),
                            "total": 0,
                            "total_pages": 1,
                        },
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    },
                )
            else:
                return CustomResponse(
                    message="No registrations found to generate an Excel file.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

        # Validate ownership
        first_registration = queryset.first()
        if not hasattr(first_registration.opportunity, "created_by"):
            return CustomResponse(
                message="Unable to verify opportunity ownership due to an internal error.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        if first_registration.opportunity.created_by != user:
            return CustomResponse(
                message="You do not have permission to view registrations for this opportunity.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        if download:
            try:
                # Generate Excel file using the filtered queryset
                workbook = openpyxl.Workbook()
                worksheet = workbook.active
                worksheet.title = "Volunteers"

                # Define headers for the Excel file
                headers = ["Volunteer Name", "Email", "Contact Number", "Team", "Role"]
                worksheet.append(headers)

                # Set column widths for readability
                column_widths = {"A": 20, "B": 30, "C": 30, "D": 25, "E": 25}
                for col, width in column_widths.items():
                    worksheet.column_dimensions[col].width = width

                # Populate Excel with data from the filtered queryset
                for registration in queryset:
                    team_name = (
                        registration.assignments.team.team_name_en
                        if registration.assignments and registration.assignments.team
                        else "Not Assigned"
                    )
                    role_name = (
                        registration.assignments.role.role_name_en
                        if registration.assignments and registration.assignments.role
                        else "Not Assigned"
                    )
                    row = [
                        registration.user.get_full_name() or registration.user.username,
                        registration.user.email,
                        registration.user.country_code + " " + registration.user.phone_number,
                        team_name,
                        role_name,
                    ]
                    worksheet.append(row)

                # Save the workbook to a buffer
                buffer = BytesIO()
                workbook.save(buffer)
                buffer.seek(0)

                # Define file path and name
                filename = "List of Registered Volunteers.xlsx"
                file_path = os.path.join(
                    settings.STORAGE_PATH,
                    "volunteer_opportunity_sheets",
                    str(opportunity_id),
                    filename,
                )
                default_storage.save(file_path, ContentFile(buffer.getvalue()))
                download_url = default_storage.url(file_path)

                return JsonResponse({"downloadUrl": download_url})

            except Exception as e:
                return CustomResponse(
                    message=f"Failed to generate Excel file: {str(e)}",
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

        # Default list response with pagination
        try:
            self.paginator.queryset = queryset
            page = self.paginate_queryset(queryset)
        except Exception:
            page = []
            serializer = self.get_serializer(page, many=True)
            return CustomResponse(
                data=serializer.data,
                message="Registrations retrieved successfully.",
                status_code=status.HTTP_200_OK,
                meta={
                    "pagination": {
                        "page": 1,
                        "limit": self.paginator.get_page_size(request),
                        "total": queryset.count(),
                        "total_pages": 1,
                    },
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
            )

        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.user != request.user:
            return CustomResponse(
                message="You can only delete your own registrations.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        instance.is_deleted = True
        instance.deleted_at = timezone.now()
        instance.opportunity.participants_needed += 1
        instance.opportunity.save()
        instance.save()
        assignment = VolunteerOpportunityAssignment.objects.filter(
            registration=instance
        ).first()
        if assignment:
            assignment.is_deleted = True
            assignment.deleted_at = timezone.now()
            assignment.save()
        return CustomResponse(
            message="Registration and associated assignment soft deleted successfully.",
            status_code=status.HTTP_204_NO_CONTENT,
        )


class VolunteerOpportunityTeamViewSet(viewsets.ModelViewSet):
    serializer_class = VolunteerOpportunityTeamSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = VolunteerOpportunityTeam.objects.filter(is_deleted=False)
    # Add pagination class
    pagination_class = CustomPagination

    def get_queryset(self):
        queryset = self.queryset
        # Filter out teams where opportunity is None
        queryset = queryset.filter(opportunity__isnull=False)

        # For the list action, allow any authenticated user to view teams
        if self.action == "list":
            # Ensure teams are only from non-deleted opportunities
            queryset = queryset.filter(opportunity__is_deleted=False)

            opportunity_id = self.request.query_params.get("opportunity_id")
            if opportunity_id:
                # Ensure the opportunity exists and is not soft-deleted
                try:
                    VolunteerOpportunity.objects.get(id=opportunity_id, is_deleted=False)
                except VolunteerOpportunity.DoesNotExist:
                    self.permission_denied(
                        request=self.request,
                        message="Opportunity does not exist or has been deleted.",
                    )
                queryset = queryset.filter(opportunity__id=opportunity_id)
            # If no opportunity_id is provided, return an empty queryset
            else:
                queryset = queryset.none()
        else:
            # For other actions, restrict to the opportunity creator
            queryset = queryset.filter(
                opportunity__created_by=self.request.user, opportunity__is_deleted=False
            )

        return queryset

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return CustomResponse(
            data=serializer.data,
            message="Team created successfully",
            status_code=status.HTTP_201_CREATED,
        )

    def perform_create(self, serializer):
        serializer.save()

    def list(self, request, *args, **kwargs):
        """
        List all teams for a specific opportunity.
        Any authenticated user can view the teams.
        Requires opportunity_id as a query parameter.
        """
        queryset = self.filter_queryset(self.get_queryset())
        # Apply pagination
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        # Fallback for when pagination is not applied
        serializer = self.get_serializer(queryset, many=True)
        return CustomResponse(
            data=serializer.data,
            message="Teams retrieved successfully",
            status_code=status.HTTP_200_OK,
        )

    def retrieve(self, request, *args, **kwargs):
        """
        Retrieve a specific team.
        Only the opportunity creator can view the team.
        """
        instance = self.get_object()

        # Check if the opportunity exists
        if instance.opportunity is None:
            self.permission_denied(
                request,
                message="This team is not associated with a valid opportunity and cannot be retrieved.",
            )

        # Check if the opportunity is soft-deleted
        if instance.opportunity.is_deleted:
            self.permission_denied(
                request, message="The associated opportunity has been deleted."
            )

        # Check if the user is the opportunity creator
        if instance.opportunity.created_by != request.user:
            self.permission_denied(
                request, message="You can only view teams for opportunities you created."
            )

        serializer = self.get_serializer(instance)
        return CustomResponse(
            data=serializer.data,
            message="Team retrieved successfully",
            status_code=status.HTTP_200_OK,
        )

    def update(self, request, *args, **kwargs):
        """
        Update a team (supports PATCH for partial updates).
        Only the opportunity creator can update the team.
        """
        partial = kwargs.pop("partial", False)
        instance = self.get_object()

        # Check if the opportunity exists
        if instance.opportunity is None:
            self.permission_denied(
                request,
                message="This team is not associated with a valid opportunity and cannot be updated.",
            )

        # Check if the opportunity is soft-deleted
        if instance.opportunity.is_deleted:
            self.permission_denied(
                request, message="The associated opportunity has been deleted."
            )

        # Check if the user is the opportunity creator
        if instance.opportunity.created_by != request.user:
            self.permission_denied(
                request, message="You can only update teams for opportunities you created."
            )

        serializer = self.get_serializer(
            instance, data=request.data, partial=partial, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return CustomResponse(
            data=serializer.data,
            message="Team updated successfully",
            status_code=status.HTTP_200_OK,
        )

    def perform_update(self, serializer):
        serializer.save()

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.opportunity is None:
            self.permission_denied(
                request,
                message="This team is not associated with a valid opportunity and cannot be deleted.",
            )

        # Check if the opportunity is soft-deleted
        if instance.opportunity.is_deleted:
            self.permission_denied(
                request, message="The associated opportunity has been deleted."
            )

        if instance.opportunity.created_by != request.user:
            self.permission_denied(
                request, message="You can only delete teams for opportunities you created."
            )

        # Soft delete
        instance.is_deleted = True
        instance.deleted_at = timezone.now()
        instance.save()
        return CustomResponse(
            message="Team soft deleted successfully",
            status_code=status.HTTP_204_NO_CONTENT,
        )


class ListAllOpportunities(APIView):
    # Allow both authenticated and unauthenticated users
    permission_classes = [AllowAny]
    pagination_class = CustomPagination

    def get(self, request):
        # Check if user is authenticated
        is_authenticated = request.user and request.user.is_authenticated
        # token_from_params = request.query_params.get("token")
        search_term = request.query_params.get("search", "").lower()
        opportunity_type = request.query_params.get("opportunity_type", "").lower()
        filter_type = request.query_params.get("filter_type", "").lower()

        # Initialize empty querysets
        volunteer_opportunities = VolunteerOpportunity.objects.none()
        learn_serve_opportunities = LearnServeOpportunity.objects.none()

        # Base visibility logic for authenticated vs unauthenticated users
        if is_authenticated:
            # For authenticated users without token
            # if not token_from_params:
            # Show public approved opportunities + user's own
            public_volunteer = VolunteerOpportunity.objects.filter(
                is_public=True, is_deleted=False, approval_status="approved"
            )
            own_volunteer = VolunteerOpportunity.objects.filter(
                created_by=request.user, is_deleted=False
            )
            volunteer_opportunities = (public_volunteer | own_volunteer).distinct()

            # Same for learn_serve
            if hasattr(LearnServeOpportunity, "is_public"):
                public_learn_serve = LearnServeOpportunity.objects.filter(
                    is_public=True, approval_status="approved"
                )
                own_learn_serve = LearnServeOpportunity.objects.filter(created_by=request.user)
                learn_serve_opportunities = (public_learn_serve | own_learn_serve).distinct()
            else:
                # If no is_public field, show approved + own
                public_learn_serve = LearnServeOpportunity.objects.filter(
                    approval_status="approved"
                )
                own_learn_serve = LearnServeOpportunity.objects.filter(created_by=request.user)
                learn_serve_opportunities = (public_learn_serve | own_learn_serve).distinct()
            # else:
            #     # With token, access all opportunities
            #     volunteer_opportunities = VolunteerOpportunity.objects.filter(is_deleted=False)
            #     learn_serve_opportunities = LearnServeOpportunity.objects.filter(is_deleted=False)
        else:
            # For unauthenticated users, only show public approved opportunities
            volunteer_opportunities = VolunteerOpportunity.objects.filter(
                is_public=True, is_deleted=False, approval_status="approved"
            )

            if hasattr(LearnServeOpportunity, "is_public"):
                learn_serve_opportunities = LearnServeOpportunity.objects.filter(
                    is_public=True, approval_status="approved"
                )
            else:
                learn_serve_opportunities = LearnServeOpportunity.objects.filter(
                    approval_status="approved"
                )

        # Apply filter_type parameter for different filter options
        if filter_type:
            if filter_type == "organized":
                # Show opportunities created by the user
                if is_authenticated:
                    volunteer_opportunities = VolunteerOpportunity.objects.filter(
                        created_by=request.user, is_deleted=False
                    )
                    learn_serve_opportunities = LearnServeOpportunity.objects.filter(
                        created_by=request.user
                    )
                else:
                    # For unauthenticated users, return empty querysets
                    volunteer_opportunities = VolunteerOpportunity.objects.none()
                    learn_serve_opportunities = LearnServeOpportunity.objects.none()

            elif filter_type == "volunteer":
                # Show volunteer opportunities the user has registered for
                if is_authenticated:
                    volunteer_registrations = VolunteerOpportunityRegistration.objects.filter(
                        user=request.user, is_deleted=False
                    ).values_list("opportunity_id", flat=True)

                    volunteer_opportunities = VolunteerOpportunity.objects.filter(
                        id__in=volunteer_registrations, is_deleted=False
                    )
                    learn_serve_opportunities = LearnServeOpportunity.objects.none()
                else:
                    volunteer_opportunities = VolunteerOpportunity.objects.none()
                    learn_serve_opportunities = LearnServeOpportunity.objects.none()

            elif filter_type == "attendee":
                # Show learn & serve opportunities the user has registered for
                if is_authenticated:
                    learn_serve_registrations = (
                        LearnServeOpportunityRegistration.objects.filter(
                            user=request.user
                        ).values_list("opportunity_id", flat=True)
                    )

                    learn_serve_opportunities = LearnServeOpportunity.objects.filter(
                        id__in=learn_serve_registrations
                    )
                    volunteer_opportunities = VolunteerOpportunity.objects.none()
                else:
                    volunteer_opportunities = VolunteerOpportunity.objects.none()
                    learn_serve_opportunities = LearnServeOpportunity.objects.none()

            elif filter_type == "sponsored":
                # Show opportunities sponsored by the organization user
                if (
                    is_authenticated
                    and hasattr(request.user, "user_type")
                    and request.user.user_type == "organization"
                ):
                    # Check volunteer opportunities sponsored by this organization
                    volunteer_opportunities = VolunteerOpportunity.objects.filter(
                        opportunity_sponsor_images__organization__user=request.user,
                        is_deleted=False,
                    ).distinct()

                    # Check learn_serve opportunities sponsored by this organization
                    learn_serve_opportunities = LearnServeOpportunity.objects.filter(
                        opportunity_sponsor_images__organization__user=request.user
                    ).distinct()
                else:
                    volunteer_opportunities = VolunteerOpportunity.objects.none()
                    learn_serve_opportunities = LearnServeOpportunity.objects.none()

        # Apply opportunity_type filter with exact matching
        if opportunity_type:
            # Exact matching for volunteer type
            if opportunity_type == "volunteer":
                learn_serve_opportunities = LearnServeOpportunity.objects.none()

                # Apply volunteer-specific filters
                # Date Range Filter for volunteer opportunities
                start_date = request.query_params.get("start_date")
                end_date = request.query_params.get("end_date")

                if start_date:
                    volunteer_opportunities = volunteer_opportunities.filter(
                        start_date__gte=start_date
                    )
                if end_date:
                    volunteer_opportunities = volunteer_opportunities.filter(
                        end_date__lte=end_date
                    )

                # Hour Range Filter for volunteer opportunities
                min_hours = request.query_params.get("min_hours")
                max_hours = request.query_params.get("max_hours")

                if min_hours:
                    volunteer_opportunities = volunteer_opportunities.filter(
                        volunteer_hours_per_day__gte=float(min_hours)
                    )
                if max_hours:
                    volunteer_opportunities = volunteer_opportunities.filter(
                        volunteer_hours_per_day__lte=float(max_hours)
                    )

                # Tags/Interests Filter
                tags = request.query_params.getlist("tags")
                if tags:
                    volunteer_opportunities = volunteer_opportunities.filter(
                        Q(interests__name_en__in=tags) | Q(interests__name_ar__in=tags)
                    ).distinct()

                # Filter by user's interests if requested
                my_interests = request.query_params.get("my_interests", "").lower() == "true"
                if my_interests and is_authenticated:
                    # Get the user's interests
                    user_interests = []
                    if (
                        hasattr(request.user, "volunteer_profile")
                        and request.user.volunteer_profile
                    ):
                        user_interests = list(
                            request.user.volunteer_profile.interests.all().values_list(
                                "id", flat=True
                            )
                        )

                    if user_interests:
                        volunteer_opportunities = volunteer_opportunities.filter(
                            interests__id__in=user_interests
                        ).distinct()
                    else:
                        # If user has no interests, return empty set to avoid showing irrelevant opportunities
                        volunteer_opportunities = VolunteerOpportunity.objects.none()

            # Exact matching for learn & serve type
            elif opportunity_type == "learn":
                volunteer_opportunities = VolunteerOpportunity.objects.none()

                # Apply learn-specific filters
                # Date Range Filter for learn opportunities
                start_date = request.query_params.get("start_date")
                end_date = request.query_params.get("end_date")

                if start_date:
                    learn_serve_opportunities = learn_serve_opportunities.filter(
                        start_date__gte=start_date
                    )
                if end_date:
                    learn_serve_opportunities = learn_serve_opportunities.filter(
                        end_date__lte=end_date
                    )

                # Learning Type Filter
                learning_type = request.query_params.get("learning_type")
                if learning_type and hasattr(LearnServeOpportunity, "learning_type"):
                    learn_serve_opportunities = learn_serve_opportunities.filter(
                        learning_type=learning_type
                    )

                # Tags/Interests Filter
                tags = request.query_params.getlist("tags")
                if tags:
                    learn_serve_opportunities = learn_serve_opportunities.filter(
                        Q(interests__name_en__in=tags) | Q(interests__name_ar__in=tags)
                    ).distinct()

        # Apply text search if provided (for finding by title)
        if search_term:
            search_query = Q(title_en__icontains=search_term) | Q(
                title_ar__icontains=search_term
            )
            volunteer_opportunities = volunteer_opportunities.filter(search_query)
            learn_serve_opportunities = learn_serve_opportunities.filter(search_query)

        # Apply Opportunity Status Filter
        opportunity_status = request.query_params.get("opportunity_status")
        if opportunity_status:
            # Validate the status value
            valid_statuses = [choice[0] for choice in OpportunityStatusChoices.choices]
            if opportunity_status not in valid_statuses:
                return CustomResponse(
                    message=f"Invalid opportunity_status value: {opportunity_status}. Valid options are: {', '.join(valid_statuses)}",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            volunteer_opportunities = volunteer_opportunities.filter(
                opportunity_status=opportunity_status
            )
            learn_serve_opportunities = learn_serve_opportunities.filter(
                opportunity_status=opportunity_status
            )

        # Serialize the opportunity data
        serialized_volunteer = VolunteerOpportunitySerializer(
            volunteer_opportunities, many=True, context={"request": request}
        ).data

        serialized_learn_serve = LearnServeOpportunitySerializer(
            learn_serve_opportunities, many=True, context={"request": request}
        ).data

        # Combine into a single list
        combined_data = serialized_volunteer + serialized_learn_serve

        # Sort combined data by created_at (descending)
        combined_data.sort(key=lambda x: x.get("created_at", ""), reverse=True)

        # Apply pagination
        paginator = self.pagination_class()
        try:
            page = paginator.paginate_queryset(combined_data, request, view=self)
            if page is not None:
                return paginator.get_paginated_response(page)
            return CustomResponse(
                data=combined_data,
                message="Opportunities retrieved successfully",
                status_code=status.HTTP_200_OK,
            )
        except Exception as e:  # noqa
            return CustomResponse(
                data=combined_data,
                message="Opportunities retrieved successfully",
                status_code=status.HTTP_200_OK,
            )


class LearnServeOpportunityTimeSlotViewSet(viewsets.ModelViewSet):
    serializer_class = LearnServeOpportunityTimeSlotSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["date"]
    pagination_class = CustomPagination

    def get_queryset(self):
        opportunity_id = self.request.query_params.get("opportunity_id")
        if not opportunity_id:
            return LearnServeOpportuntiyTimeSlot.objects.none()

        # Get all time slots for the opportunity
        time_slots = LearnServeOpportuntiyTimeSlot.objects.filter(
            opportunity_id=opportunity_id, is_deleted=False
        ).select_related("opportunity")

        # Filter time slots that have available capacity
        available_time_slots = []
        for time_slot in time_slots:
            # Count registrations with this time slot
            registrations_count = LearnServeOpportunityAssignment.objects.filter(
                time_slot=time_slot, is_deleted=False
            ).count()

            # Add time slot to result if it has capacity
            if registrations_count < time_slot.participants_needed:
                available_time_slots.append(time_slot.id)

        return time_slots.filter(id__in=available_time_slots)

    def _get_remaining_participants(self, opportunity):
        """Helper method to calculate remaining participants."""
        total_existing = (
            LearnServeOpportuntiyTimeSlot.objects.filter(opportunity=opportunity).aggregate(
                total=models.Sum("participants_needed")
            )["total"]
            or 0
        )
        return opportunity.participants_needed - total_existing

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        opportunity_id = request.query_params.get("opportunity_id")
        opportunity = get_object_or_404(LearnServeOpportunity, id=opportunity_id)

        page = self.paginate_queryset(queryset)
        remaining = self._get_remaining_participants(opportunity)

        if page is not None:
            serializer = self.get_serializer(page, many=True)
            response = self.get_paginated_response(serializer.data)
            # Add remaining participants to meta
            response.data["meta"]["remaining_participants"] = remaining
            return response

        serializer = self.get_serializer(queryset, many=True)
        return CustomResponse(
            data=serializer.data,
            message="Time slots retrieved successfully",
            status_code=status.HTTP_200_OK,
            meta={"remaining_participants": remaining},
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        opportunity = instance.opportunity
        serializer = self.get_serializer(instance)
        remaining = self._get_remaining_participants(opportunity)
        return CustomResponse(
            data=serializer.data,
            message="Time slot retrieved successfully",
            status_code=status.HTTP_200_OK,
            meta={"remaining_participants": remaining},
        )

    def perform_create(self, serializer):
        opportunity = serializer.validated_data["opportunity"]
        if opportunity.created_by != self.request.user:
            return CustomResponse(
                message="Only the opportunity creator can create time slots.",
                status_code=status.HTTP_403_FORBIDDEN,
                errors={"permission": "Forbidden"},
            )
        serializer.save()
        return CustomResponse(
            data=serializer.data,
            message="Time slot created successfully",
            status_code=status.HTTP_201_CREATED,
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        response = self.perform_create(serializer)
        if response.status_code >= 400:
            return response
        headers = self.get_success_headers(serializer.data)
        return CustomResponse(
            data=serializer.data,
            message="Time slot created successfully",
            status_code=status.HTTP_201_CREATED,
            headers=headers,
        )

    def perform_update(self, serializer):
        instance = self.get_object()
        if instance.opportunity.created_by != self.request.user:
            return CustomResponse(
                message="Only the opportunity creator can update time slots.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        serializer.save()

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        response = self.perform_update(serializer)
        if response and response.status_code >= 400:
            return response
        return CustomResponse(
            data=serializer.data,
            message="Time slot updated successfully",
            status_code=status.HTTP_200_OK,
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.opportunity.created_by != request.user:
            return CustomResponse(
                message="Only the opportunity creator can delete time slots.",
                status_code=status.HTTP_403_FORBIDDEN,
                errors={"permission": "Forbidden"},
            )
        instance.is_deleted = True
        instance.deleted_at = timezone.now()
        instance.save()
        return CustomResponse(
            message="Time slot deleted successfully", status_code=status.HTTP_204_NO_CONTENT
        )


class LearnServeOpportunityRegistrationView(generics.CreateAPIView):
    serializer_class = LearnServeOpportunityRegistrationSerializer

    def _get_remaining_slots(self, opportunity):
        total_registrations = LearnServeOpportunityRegistration.objects.filter(
            opportunity=opportunity
        ).count()
        return max(0, opportunity.participants_needed - total_registrations)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        registration = serializer.save()  # noqa

        opportunity = serializer.validated_data["opportunity"]
        remaining_slots = self._get_remaining_slots(opportunity)

        # Include age details in response
        user_age = calculate_age(request.user.birth_year)
        required_age = opportunity.age

        return CustomResponse(
            data=serializer.data,
            message="Successfully registered for the opportunity",
            status_code=status.HTTP_201_CREATED,
            meta={
                "remaining_slots": remaining_slots,
                "user_age": user_age,
                "required_age": required_age,
            },
        )


class LearnServeOpportunityRegistrationListView(generics.ListAPIView):
    serializer_class = LearnServeOpportunityListRegistrationSerializer
    pagination_class = CustomPagination

    def get_queryset(self):
        opportunity_id = self.kwargs.get("opportunity_id")
        opportunity = get_object_or_404(LearnServeOpportunity, id=opportunity_id)

        # Check if the user is the opportunity creator
        if opportunity.created_by != self.request.user:
            return LearnServeOpportunityRegistration.objects.none()

        queryset = LearnServeOpportunityRegistration.objects.filter(
            opportunity_id=opportunity_id
        ).select_related("user", "opportunity")

        # Search by name (first_name or last_name)
        search_query = self.request.query_params.get("search", None)
        print("search_query: ", search_query)
        if search_query:
            queryset = queryset.annotate(
                full_name=Concat(
                    models.F("user__first_name"),
                    models.Value(" "),
                    models.F("user__last_name"),
                )
            ).filter(
                Q(user__first_name__icontains=search_query)
                | Q(user__last_name__icontains=search_query)
                | Q(full_name__icontains=search_query)
            )

        return queryset

    def list(self, request, *args, **kwargs):
        # Check for download flag
        download = self.request.query_params.get("download", "false").lower() == "true"
        opportunity_id = self.kwargs.get("opportunity_id")
        # Get the filtered queryset
        queryset = self.filter_queryset(self.get_queryset())

        if download:
            if not opportunity_id:
                return CustomResponse(
                    message="Opportunity ID is required to download registrations.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            if not queryset.exists():
                return CustomResponse(
                    message="No registrations found to generate an Excel file.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            try:
                # Determine opportunity type (assuming this is a LearnServe viewset)
                opportunity = LearnServeOpportunity.objects.get(id=opportunity_id)
                if opportunity.created_by != request.user:
                    return CustomResponse(
                        message="You are not authorized to download this data.",
                        status_code=status.HTTP_403_FORBIDDEN,
                    )

                # Generate Excel file
                workbook = openpyxl.Workbook()
                worksheet = workbook.active
                worksheet.title = "Volunteers"

                # Define headers for learn_serve
                headers = ["Volunteer Name", "Attendance"]
                worksheet.append(headers)

                # Set column widths
                column_widths = {"A": 20, "B": 15}
                for col, width in column_widths.items():
                    worksheet.column_dimensions[col].width = width

                # Populate Excel with data from the filtered queryset
                for registration in queryset:
                    row = [
                        registration.user.get_full_name() or registration.user.username,
                        "Attended" if registration.is_attended else "Not Attended",
                    ]
                    worksheet.append(row)

                # Save to BytesIO buffer
                buffer = BytesIO()
                workbook.save(buffer)
                buffer.seek(0)

                # Updated lines start here
                # Generate the filename
                filename = "List of Registered Volunteers.xlsx"
                # Use STORAGE_PATH from settings and include opportunity_id in the path (assuming learn_serve)
                file_path = os.path.join(
                    settings.STORAGE_PATH,
                    "learn_serve_opportunity_sheets",
                    str(opportunity_id),
                    filename,
                )
                # Updated lines end here

                # Save to storage (e.g., S3/MinIO)
                default_storage.save(file_path, ContentFile(buffer.getvalue()))
                download_url = default_storage.url(file_path)

                return JsonResponse({"downloadUrl": download_url})

            except LearnServeOpportunity.DoesNotExist:
                return CustomResponse(
                    message=f"Learn Serve Opportunity with ID {opportunity_id} not found.",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            except Exception as e:
                return CustomResponse(
                    message=f"Failed to generate Excel file: {str(e)}",
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

        # Default list response with pagination
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return CustomResponse(
            data=serializer.data,
            message="Registered volunteers retrieved successfully",
            status_code=status.HTTP_200_OK,
        )


class UpdateAttendanceView(generics.UpdateAPIView):
    serializer_class = UpdateAttendanceSerializer

    def get_queryset(self):
        opportunity_id = self.kwargs.get("opportunity_id")
        opportunity = get_object_or_404(LearnServeOpportunity, id=opportunity_id)

        # Check if the user is the opportunity creator
        if opportunity.created_by != self.request.user:
            return LearnServeOpportunityRegistration.objects.none()

        return LearnServeOpportunityRegistration.objects.filter(opportunity_id=opportunity_id)

    def update(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        opportunity_id = self.kwargs.get("opportunity_id")  # noqa
        mark_all = serializer.validated_data.get("mark_all")
        registration_ids = serializer.validated_data.get("registration_ids")
        is_attended = serializer.validated_data["is_attended"]

        # Determine which registrations to update
        if mark_all:
            registrations = self.get_queryset()
        else:
            registrations = self.get_queryset().filter(id__in=registration_ids)

        # Update is_attended for the selected registrations
        updated_count = registrations.update(is_attended=is_attended)

        return CustomResponse(
            data={"updated_count": updated_count},
            message=f"Successfully updated attendance for {updated_count} registration(s)",
            status_code=status.HTTP_200_OK,
        )


class OpportunityFeedbackViewSet(viewsets.ModelViewSet):
    queryset = OpportunityFeedback.objects.filter(is_deleted=False)
    serializer_class = OpportunityFeedbackSerializer
    pagination_class = CustomPagination

    def get_queryset(self):
        queryset = self.queryset
        opportunity_id = self.request.query_params.get("opportunity_id")
        if opportunity_id:
            queryset = queryset.filter(
                learn_serve_opportunity=opportunity_id, is_deleted=False
            )
        return queryset

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.user != request.user:
            return CustomResponse(
                message="You can only update your own feedback.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.user != request.user:
            return CustomResponse(
                message="You can only delete your own feedback.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        instance.is_deleted = True
        instance.deleted_at = timezone.now()
        instance.save()
        return CustomResponse(
            message="Feedback deleted successfully.",
            status_code=status.HTTP_204_NO_CONTENT,
        )


class FeedbackLikeView(APIView):
    def post(self, request, feedback_id):
        feedback = get_object_or_404(OpportunityFeedback, id=feedback_id, is_deleted=False)
        if not request.user.is_authenticated:
            return CustomResponse(
                message="You must be logged in to like a feedback.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )
        like, created = FeedbackLike.objects.get_or_create(
            user=request.user, feedback=feedback
        )

        if not created:
            like.is_liked = not like.is_liked
            like.save()
        else:
            like.is_liked = True
            like.save()

        feedback.is_read = True
        feedback.save()

        serializer = FeedbackLikeSerializer(like)
        return CustomResponse(
            data=serializer.data,
            message="Feedback like status updated successfully.",
            status_code=status.HTTP_200_OK,
        )


class VolunteerAttendanceView(APIView):
    """
    API View to handle volunteer QR code scanning for attendance tracking.
    POST: Scan a volunteer's QR code to record entry/exit time automatically
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        opportunity_id = request.data.get("opportunity_id")
        volunteer_uuid = request.data.get("volunteer_uuid")
        attendance_type = request.data.get("attendance_type")  # Optional

        # Validate required parameters
        missing_params = []
        if not opportunity_id:
            missing_params.append("opportunity_id")

        if not volunteer_uuid:
            missing_params.append("volunteer_uuid")

        if missing_params:
            return CustomResponse(
                message=f"Missing required parameter(s): {', '.join(missing_params)}",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Validate attendance_type if provided
        if attendance_type and attendance_type not in [
            AttendanceStatusChoices.ENTRY,
            AttendanceStatusChoices.EXIT,
        ]:
            return CustomResponse(
                message=f"Attendance type must be either '{AttendanceStatusChoices.ENTRY}' or '{AttendanceStatusChoices.EXIT}'.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Validate the opportunity exists and user has permission
        try:
            opportunity = VolunteerOpportunity.objects.get(id=opportunity_id, is_deleted=False)

            # Check if user has permission to manage attendance for this opportunity
            if not request.user.is_staff and opportunity.created_by != request.user:
                return CustomResponse(
                    message="You don't have permission to manage attendance for this opportunity.",
                    status_code=status.HTTP_403_FORBIDDEN,
                )

        except VolunteerOpportunity.DoesNotExist:
            return CustomResponse(
                message=f"Opportunity with ID {opportunity_id} does not exist.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        # Validate the volunteer exists
        try:
            volunteer = VolunteerProfile.objects.get(uuid=volunteer_uuid)
        except VolunteerProfile.DoesNotExist:
            return CustomResponse(
                message=f"Volunteer with UUID {volunteer_uuid} does not exist.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        # Validate registration
        try:
            registration = VolunteerOpportunityRegistration.objects.get(
                opportunity=opportunity, user=volunteer.user, is_deleted=False
            )

            if registration.status != OrganizationStatusChoices.APPROVED:
                return CustomResponse(
                    message=f"Volunteer registration has not been approved yet. Current status: {registration.status}",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

        except VolunteerOpportunityRegistration.DoesNotExist:
            return CustomResponse(
                message="This volunteer is not registered for this opportunity. Please register before checking in.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        data = {"volunteer_uuid": volunteer_uuid, "opportunity_id": opportunity_id}

        # Add attendance_type only if it's provided
        if attendance_type:
            data["attendance_type"] = attendance_type

        serializer = VolunteerOpportunityAttendanceSerializer(
            data=data, context={"request": request}
        )

        try:
            serializer.is_valid(raise_exception=True)
            attendance = serializer.save()

            volunteer_name = (
                attendance.registration.user.get_full_name()
                or attendance.registration.user.email
            )

            # Determine the type of action that was taken
            if attendance.attendance_status == AttendanceStatusChoices.ENTRY:
                # Entry was recorded
                # Get total attendance for this volunteer at this opportunity
                total_attendance_count = VolunteerOpportunityAttendance.objects.filter(
                    registration__user=attendance.registration.user,
                    registration__opportunity=attendance.registration.opportunity,
                    is_deleted=False,
                ).count()

                # Get completed attendance count
                completed_attendance_count = VolunteerOpportunityAttendance.objects.filter(
                    registration__user=attendance.registration.user,
                    registration__opportunity=attendance.registration.opportunity,
                    attendance_status=AttendanceStatusChoices.COMPLETED,
                    is_deleted=False,
                ).count()

                return CustomResponse(
                    message=f"Entry time recorded for {volunteer_name}.",
                    data={
                        "id": attendance.id,
                        "volunteer_name": volunteer_name,
                        "entry_time": attendance.entry_time,
                        "status": AttendanceStatusChoices.ENTRY,
                        "total_attendances": total_attendance_count,
                        "completed_attendances": completed_attendance_count,
                    },
                    status_code=status.HTTP_200_OK,
                )
            elif attendance.attendance_status == AttendanceStatusChoices.COMPLETED:
                # Exit was recorded - include statistics
                volunteer = attendance.registration.user.volunteer_profile

                # Calculate total hours for this volunteer at this opportunity
                total_hours = (
                    VolunteerOpportunityAttendance.objects.filter(
                        registration__user=attendance.registration.user,
                        registration__opportunity=attendance.registration.opportunity,
                        attendance_status=AttendanceStatusChoices.COMPLETED,
                        is_deleted=False,
                    ).aggregate(Sum("total_hours"))["total_hours__sum"]
                    or 0
                )

                return CustomResponse(
                    message=f"Exit time recorded for {volunteer_name}.",
                    data={
                        "id": attendance.id,
                        "volunteer_name": volunteer_name,
                        "entry_time": attendance.entry_time,
                        "exit_time": attendance.exit_time,
                        "hours_contributed": attendance.total_hours,
                        "status": AttendanceStatusChoices.COMPLETED,
                        "total_hours_at_opportunity": round(total_hours, 2),
                        "volunteer_statistics": {
                            "total_hours": volunteer.total_volunteer_hours,
                            "current_year_hours": volunteer.current_year_hours,
                            "total_opportunities": volunteer.total_opportunities,
                        },
                    },
                    status_code=status.HTTP_200_OK,
                )
            else:
                return CustomResponse(
                    message=f"Attendance status updated for {volunteer_name}.",
                    data={
                        "id": attendance.id,
                        "volunteer_name": volunteer_name,
                        "entry_time": attendance.entry_time,
                        "exit_time": attendance.exit_time,
                        "status": attendance.attendance_status,
                    },
                    status_code=status.HTTP_200_OK,
                )

        except serializers.ValidationError as e:
            error_detail = e.detail
            error_message = "Validation error"

            # Extract more specific error messages if available
            if isinstance(error_detail, dict):
                if "registration" in error_detail:
                    error_message = error_detail["registration"]
                elif "attendance_type" in error_detail:
                    error_message = error_detail["attendance_type"]

            return CustomResponse(
                message=error_message,
                data=error_detail,
                status_code=status.HTTP_400_BAD_REQUEST,
            )


class VolunteerAttendanceHistoryView(generics.ListAPIView):
    """
    View to retrieve attendance history for volunteers or opportunities
    """

    serializer_class = VolunteerOpportunityAttendanceSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = CustomPagination

    def get_queryset(self):
        queryset = VolunteerOpportunityAttendance.objects.filter(is_deleted=False)

        # Filter by opportunity if provided
        opportunity_id = self.request.query_params.get("opportunity_id")
        if opportunity_id:
            queryset = queryset.filter(registration__opportunity_id=opportunity_id)

        # Filter by volunteer if provided
        volunteer_uuid = self.request.query_params.get("volunteer_uuid")
        if volunteer_uuid:
            queryset = queryset.filter(
                registration__user__volunteer_profile__uuid=volunteer_uuid
            )

        # Filter by registration if provided
        registration_id = self.request.query_params.get("registration_id")
        if registration_id:
            queryset = queryset.filter(registration_id=registration_id)

        # Filter by date range if provided
        start_date = self.request.query_params.get("start_date")
        if start_date:
            queryset = queryset.filter(attended_date__gte=start_date)

        end_date = self.request.query_params.get("end_date")
        if end_date:
            queryset = queryset.filter(attended_date__lte=end_date)

        # Ensure user has appropriate permissions
        user = self.request.user
        if not user.is_staff:
            # Regular users can only view attendance for:
            # 1. Opportunities they created (as organization)
            # 2. Their own volunteer attendance
            queryset = queryset.filter(
                Q(registration__opportunity__created_by=user)
                | Q(  # Opportunities they created
                    registration__user=user
                )  # Their own attendance
            )

        return queryset.order_by("-attended_date", "-entry_time")

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)

        if page is not None:
            serializer = self.get_serializer(page, many=True)
            paginated_response = self.get_paginated_response(serializer.data)

            # Calculate total hours for the filtered data
            total_hours = queryset.aggregate(Sum("total_hours"))["total_hours__sum"] or 0

            # Add total hours to response data
            response_data = paginated_response.data
            response_data["total_hours"] = round(total_hours, 2)

            return CustomResponse(
                data=response_data,
                message="Attendance records retrieved successfully",
                status_code=status.HTTP_200_OK,
            )

        serializer = self.get_serializer(queryset, many=True)
        total_hours = queryset.aggregate(Sum("total_hours"))["total_hours__sum"] or 0

        return CustomResponse(
            data={
                "results": serializer.data,
                "total_hours": round(total_hours, 2),
                "count": queryset.count(),
            },
            message="Attendance records retrieved successfully",
            status_code=status.HTTP_200_OK,
        )
