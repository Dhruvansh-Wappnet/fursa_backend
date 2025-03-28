from __future__ import annotations

from django.conf import settings
from django.db.models import Q
from django.utils import timezone
from rest_framework import permissions
from rest_framework import status as rest_status
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import LearnServeOpportunity
from .models import OpportunityStatusChoices
from .models import VolunteerOpportunity
from .models import VolunteerOpportunityAssignment
from .models import VolunteerOpportunityRegistration
from .models import VolunteerOpportunityRole
from .models import VolunteerOpportunityTeam
from .serializers import LearnServeOpportunitySerializer
from .serializers import VolunteerOpportunityAssignmentSerializer
from .serializers import VolunteerOpportunityRegistrationSerializer
from .serializers import VolunteerOpportunityRoleSerializer
from .serializers import VolunteerOpportunitySerializer
from .serializers import VolunteerOpportunityTeamSerializer
from apps.base.paginator import CustomPagination
from apps.base.response import CustomResponse


class LearnServeOpportunityViewSet(viewsets.ModelViewSet):
    """
    A viewset for viewing and editing LearnServeOpportunity instances.
    """

    serializer_class = LearnServeOpportunitySerializer
    queryset = LearnServeOpportunity.objects.all()

    def get_queryset(self):
        """
        Optionally restricts the returned opportunities,
        by filtering against query parameters in the URL.
        """
        queryset = self.queryset
        # Filter by user's opportunities if not staff
        if not self.request.user.is_staff:
            queryset = queryset.filter(created_by=self.request.user)

        # Additional filtering options
        status = self.request.query_params.get("approval_status", None)
        if status is not None:
            queryset = queryset.filter(approval_status=status)

        language = self.request.query_params.get("language", None)
        if language is not None:
            # This doesn't filter the queryset but affects serialization via to_representation
            pass

        return queryset

    def perform_create(self, serializer):
        """
        Set the created_by field to the current user during creation.
        """
        serializer.save(created_by=self.request.user)

    def perform_update(self, serializer):
        """
        Ensure only the creator or staff can update the opportunity.
        """
        instance = self.get_object()
        if instance.created_by != self.request.user and not self.request.user.is_staff:
            self.permission_denied(
                self.request, message="You do not have permission to edit this opportunity."
            )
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

    @action(detail=False, methods=["get"], permission_classes=[permissions.IsAuthenticated])
    def my_opportunities(self, request):
        """
        Custom action to get all opportunities created by the current user.
        """
        queryset = self.queryset.filter(created_by=request.user)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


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
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")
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

        status = request.query_params.get("status")
        if status:
            if status in [choice[0] for choice in OpportunityStatusChoices.choices]:
                opportunities = opportunities.filter(opportunity_status=status)
            else:
                return CustomResponse(
                    message=f"Invalid status value: {status}. Valid options are: {', '.join([choice[0] for choice in OpportunityStatusChoices.choices])}",
                    status_code=rest_status.HTTP_400_BAD_REQUEST,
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
                status_code=rest_status.HTTP_200_OK,
            )


class GetOpportunityDetails(APIView):
    permission_classes = [AllowAny]

    def get(self, request, opportunity_id):
        try:
            opportunity = VolunteerOpportunity.objects.get(id=opportunity_id)
            user_id = (
                request.query_params.get("user_id")
                if not request.user.is_authenticated
                else str(request.user.id)
            )

            # Handle private opportunity access
            if not opportunity.is_public:
                if not user_id:
                    return CustomResponse(
                        message="This is a private opportunity. User ID is required.",
                        status_code=rest_status.HTTP_403_FORBIDDEN,
                        errors={
                            "redirect_url": f"{settings.FRONTEND_LOGIN_URL}?opportunity_id={opportunity_id}&status=login_required"
                        },
                    )

                if request.user.is_authenticated and str(opportunity.created_by.id) == user_id:
                    serializer = VolunteerOpportunitySerializer(
                        opportunity, context={"request": request}
                    )
                    return CustomResponse(
                        data=serializer.data,
                        message="Opportunity details retrieved successfully",
                        status_code=rest_status.HTTP_200_OK,
                    )

                registered_opportunities = request.session.get("registered_opportunities", [])
                if opportunity_id in registered_opportunities:
                    serializer = VolunteerOpportunitySerializer(
                        opportunity, context={"request": request}
                    )
                    return CustomResponse(
                        data=serializer.data,
                        message="Opportunity details retrieved successfully",
                        status_code=rest_status.HTTP_200_OK,
                    )

                token = request.query_params.get("token")
                session_token_key = f"registration_token_{opportunity_id}"
                stored_token = request.session.get(session_token_key)
                if token and stored_token and token == stored_token:
                    serializer = VolunteerOpportunitySerializer(
                        opportunity, context={"request": request}
                    )
                    return CustomResponse(
                        data=serializer.data,
                        message="Opportunity details retrieved successfully",
                        status_code=rest_status.HTTP_200_OK,
                    )

                return CustomResponse(
                    message="You are not authorized to view this private opportunity.",
                    status_code=rest_status.HTTP_403_FORBIDDEN,
                    errors={
                        "redirect_url": f"{settings.FRONTEND_LOGIN_URL}?opportunity_id={opportunity_id}&status=unauthorized"
                    },
                )

            serializer = VolunteerOpportunitySerializer(
                opportunity, context={"request": request}
            )
            return CustomResponse(
                data=serializer.data,
                message="Opportunity details retrieved successfully",
                status_code=rest_status.HTTP_200_OK,
            )

        except VolunteerOpportunity.DoesNotExist:
            return CustomResponse(
                message="Opportunity not found", status_code=rest_status.HTTP_404_NOT_FOUND
            )


class OpportunityViewSet(viewsets.ModelViewSet):
    serializer_class = VolunteerOpportunitySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return VolunteerOpportunity.objects.filter(created_by=self.request.user)

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return CustomResponse(
            data=serializer.data,
            message="Opportunity created successfully",
            status_code=rest_status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(
            instance, data=request.data, partial=partial, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return CustomResponse(
            data=serializer.data,
            message="Opportunity updated successfully",
            status_code=rest_status.HTTP_200_OK,
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        self.perform_destroy(instance)
        return CustomResponse(
            message="Opportunity deleted successfully",
            status_code=rest_status.HTTP_204_NO_CONTENT,
        )


class VolunteerOpportunityRoleViewSet(viewsets.ModelViewSet):
    """
    A viewset for CRUD operations on VolunteerOpportunityRole instances.
    Only the opportunity creator or staff can perform actions.
    """

    serializer_class = VolunteerOpportunityRoleSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = VolunteerOpportunityRole.objects.filter(is_deleted=False)

    def get_queryset(self):
        """
        Return all roles for any authenticated user, with optional filtering by opportunity_id.
        No restriction to the user's own opportunities for listing.
        """
        queryset = self.queryset

        # Filter by opportunity_id from query parameters if provided
        opportunity_id = self.request.query_params.get("opportunity_id")
        if opportunity_id:
            queryset = queryset.filter(opportunity__id=opportunity_id)

        return queryset

    def perform_create(self, serializer):
        """
        Ensure the user is the creator of the opportunity.
        """
        opportunity = serializer.validated_data["opportunity"]
        if opportunity.created_by != self.request.user and not self.request.user.is_staff:
            self.permission_denied(
                self.request,
                message="You can only create roles for opportunities you created.",
            )
        serializer.save()

    def create(self, request, *args, **kwargs):
        """
        Create a new VolunteerOpportunityRole instance.
        """
        serializer = self.get_serializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return CustomResponse(
            data=serializer.data,
            message="Role created successfully",
            status_code=rest_status.HTTP_201_CREATED,
        )

    def retrieve(self, request, *args, **kwargs):
        """
        Retrieve a specific VolunteerOpportunityRole instance.
        """
        instance = self.get_object()
        # No additional permission check here since get_queryset already filters
        serializer = self.get_serializer(instance)
        return CustomResponse(
            data=serializer.data,
            message="Role retrieved successfully",
            status_code=rest_status.HTTP_200_OK,
        )

    def update(self, request, *args, **kwargs):
        """
        Update an existing VolunteerOpportunityRole instance.
        """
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
            status_code=rest_status.HTTP_200_OK,
        )

    def perform_update(self, serializer):
        serializer.save()

    def destroy(self, request, *args, **kwargs):
        """
        Soft delete a VolunteerOpportunityRole instance by setting is_deleted=True.
        Only the opportunity creator can perform this action.
        """
        instance = self.get_object()
        if instance.opportunity.created_by.id != request.user.id:
            print("instance.opportunity.created_by.id: ", instance.opportunity.created_by.id)
            print("request.user.id: ", request.user.id)
            self.permission_denied(
                request, message="You can only delete roles for opportunities you created."
            )
        # Soft delete: set is_deleted flag to True and update deleted_at
        instance.is_deleted = True
        instance.deleted_at = timezone.now()
        instance.save()
        return CustomResponse(
            message="Role soft deleted successfully",
            status_code=rest_status.HTTP_204_NO_CONTENT,
        )

    def list(self, request, *args, **kwargs):
        """
        List all VolunteerOpportunityRole instances with optional filtering.
        """
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return CustomResponse(
            data=serializer.data,
            message="Roles retrieved successfully",
            status_code=rest_status.HTTP_200_OK,
        )


class VolunteerOpportunityRegistrationViewSet(viewsets.ModelViewSet):
    serializer_class = VolunteerOpportunityRegistrationSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = VolunteerOpportunityRegistration.objects.filter(is_deleted=False)

    def get_queryset(self):
        # Only return registrations for the authenticated volunteer
        return self.queryset.filter(user=self.request.user)

    def create(self, request, *args, **kwargs):
        """
        Register an authenticated volunteer to an opportunity.
        Only volunteers can register, and participants_needed must be > 0.
        """
        serializer = self.get_serializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        opportunity = serializer.instance.opportunity
        total_required = opportunity.participants_needed  # Total number of required volunteers
        # Count total assigned users (users with assignments to teams)
        assigned_users = VolunteerOpportunityAssignment.objects.filter(
            registration__opportunity=opportunity,
            team__isnull=False,  # Only count users assigned to a team
            is_deleted=False,
        ).count()
        remaining_slots = max(
            0, total_required - assigned_users
        )  # Ensure remaining is not negative

        return CustomResponse(
            data={"registration": serializer.data, "remaining_slots": remaining_slots},
            message="Successfully registered for the opportunity.",
            status_code=rest_status.HTTP_201_CREATED,
        )

    def perform_create(self, serializer):
        serializer.save()

    def list(self, request, *args, **kwargs):
        """
        List all registrations for the authenticated volunteer.
        """
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return CustomResponse(
            data=serializer.data,
            message="Registrations retrieved successfully",
            status_code=rest_status.HTTP_200_OK,
        )

    def destroy(self, request, *args, **kwargs):
        """
        Soft delete a registration.
        Only the volunteer who registered can delete it.
        """
        instance = self.get_object()
        if instance.user != request.user:
            self.permission_denied(
                request, message="You can only delete your own registrations."
            )
        # Soft delete: set is_deleted flag to True and update deleted_at
        instance.is_deleted = True
        instance.deleted_at = timezone.now()
        # Increase participants_needed back by 1
        instance.opportunity.participants_needed += 1
        instance.opportunity.save()
        instance.save()
        return CustomResponse(
            message="Registration soft deleted successfully",
            status_code=rest_status.HTTP_204_NO_CONTENT,
        )


class VolunteerOpportunityTeamViewSet(viewsets.ModelViewSet):
    serializer_class = VolunteerOpportunityTeamSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = VolunteerOpportunityTeam.objects.filter(is_deleted=False)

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
                queryset = (
                    queryset.none()
                )  # Return empty queryset if no opportunity_id is provided
        else:
            # For other actions (create, update, retrieve, destroy), restrict to the opportunity creator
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
            status_code=rest_status.HTTP_201_CREATED,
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
        serializer = self.get_serializer(queryset, many=True)
        return CustomResponse(
            data=serializer.data,
            message="Teams retrieved successfully",
            status_code=rest_status.HTTP_200_OK,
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
            status_code=rest_status.HTTP_200_OK,
        )

    def update(self, request, *args, **kwargs):
        """
        Update a team (supports PATCH for partial updates).
        Only the opportunity creator can update the team.
        """
        partial = kwargs.pop("partial", False)  # True for PATCH, False for PUT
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
            status_code=rest_status.HTTP_200_OK,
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
            status_code=rest_status.HTTP_204_NO_CONTENT,
        )


class VolunteerOpportunityAssignmentViewSet(viewsets.ModelViewSet):
    serializer_class = VolunteerOpportunityAssignmentSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = VolunteerOpportunityAssignment.objects.filter(is_deleted=False)

    def get_queryset(self):
        queryset = self.queryset
        # Filter out assignments where registration or opportunity is soft-deleted
        queryset = queryset.filter(
            registration__is_deleted=False, registration__opportunity__is_deleted=False
        )

        queryset = queryset.filter(registration__opportunity__created_by=self.request.user)

        return queryset

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return CustomResponse(
            data=serializer.data,
            message="Assignment created successfully",
            status_code=rest_status.HTTP_201_CREATED,
        )

    def perform_create(self, serializer):
        serializer.save()

    def list(self, request, *args, **kwargs):
        """
        List all registered users for a specific opportunity, including their assignments.
        Any authenticated user can view the registered users.
        Requires opportunity_id as a query parameter.
        """
        opportunity_id = self.request.query_params.get("opportunity_id")
        if not opportunity_id:
            return CustomResponse(
                message="Opportunity ID is required.",
                status_code=rest_status.HTTP_400_BAD_REQUEST,
            )

        # Fetch all registrations for the opportunity
        registrations = VolunteerOpportunityRegistration.objects.filter(
            opportunity__id=opportunity_id, is_deleted=False, opportunity__is_deleted=False
        )

        # Fetch assignments for these registrations
        assignments = self.get_queryset().filter(registration__in=registrations)
        serializer = self.get_serializer(assignments, many=True)
        return CustomResponse(
            data=serializer.data,
            message="Registered users and their assignments retrieved successfully",
            status_code=rest_status.HTTP_200_OK,
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()

        # Check if the opportunity exists
        if instance.registration.opportunity is None:
            self.permission_denied(
                request, message="This assignment is not associated with a valid opportunity."
            )

        # Check if the opportunity is soft-deleted
        if instance.registration.opportunity.is_deleted:
            self.permission_denied(
                request, message="The associated opportunity has been deleted."
            )

        # Check if the user is the opportunity creator
        if instance.registration.opportunity.created_by != request.user:
            self.permission_denied(
                request, message="You can only view assignments for opportunities you created."
            )

        serializer = self.get_serializer(instance)
        return CustomResponse(
            data=serializer.data,
            message="Assignment retrieved successfully",
            status_code=rest_status.HTTP_200_OK,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)  # True for PATCH, False for PUT
        instance = self.get_object()

        # Check if the opportunity exists
        if instance.registration.opportunity is None:
            self.permission_denied(
                request,
                message="This assignment is not associated with a valid opportunity and cannot be updated.",
            )

        # Check if the opportunity is soft-deleted
        if instance.registration.opportunity.is_deleted:
            self.permission_denied(
                request, message="The associated opportunity has been deleted."
            )

        # Check if the user is the opportunity creator
        if instance.registration.opportunity.created_by != request.user:
            self.permission_denied(
                request,
                message="You can only update assignments for opportunities you created.",
            )

        serializer = self.get_serializer(
            instance, data=request.data, partial=partial, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return CustomResponse(
            data=serializer.data,
            message="Assignment updated successfully",
            status_code=rest_status.HTTP_200_OK,
        )

    def perform_update(self, serializer):
        serializer.save()

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()

        # Check if the opportunity exists
        if instance.registration.opportunity is None:
            self.permission_denied(
                request,
                message="This assignment is not associated with a valid opportunity and cannot be deleted.",
            )

        # Check if the opportunity is soft-deleted
        if instance.registration.opportunity.is_deleted:
            self.permission_denied(
                request, message="The associated opportunity has been deleted."
            )

        # Check if the user is the opportunity creator
        if instance.registration.opportunity.created_by != request.user:
            self.permission_denied(
                request,
                message="You can only delete assignments for opportunities you created.",
            )

        # Soft delete
        instance.is_deleted = True
        instance.deleted_at = timezone.now()
        instance.save()
        return CustomResponse(
            message="Assignment soft deleted successfully",
            status_code=rest_status.HTTP_204_NO_CONTENT,
        )
