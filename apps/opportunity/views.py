from __future__ import annotations

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth import login
from django.contrib.auth.hashers import check_password
from django.db.models import Q
from rest_framework import status as rest_status
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from .models import OpportunityStatusChoices
from .models import VolunteerOpportunity
from .serializers import translate_opportunity_data
from .serializers import UserSerializer
from .serializers import VolunteerOpportunitySerializer
from apps.authentication.models import CustomUser
from apps.base.paginator import CustomPagination
from apps.base.response import CustomResponse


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

    @action(detail=True, methods=["post"], url_path="retranslate")
    def retranslate(self, request, pk=None):
        instance = self.get_object()
        data = {
            "title_en": instance.title_en,
            "title_ar": instance.title_ar,
            "description_en": instance.description_en,
            "description_ar": instance.description_ar,
            "primary_language": instance.primary_language,
        }

        translated_data = translate_opportunity_data(data)
        if instance.primary_language == "en":
            instance.title_ar = translated_data["title_ar"]
            instance.description_ar = translated_data["description_ar"]
        else:
            instance.title_en = translated_data["title_en"]
            instance.description_en = translated_data["description_en"]

        instance.save()
        serializer = self.get_serializer(instance)
        return CustomResponse(
            data=serializer.data,
            message="Opportunity retranslated successfully",
            status_code=rest_status.HTTP_200_OK,
        )


class RegisterForOpportunity(APIView):
    permission_classes = []

    def get(self, request, opportunity_id, token):
        try:
            opportunity = VolunteerOpportunity.objects.get(
                id=opportunity_id, created_by__user_type="organization", is_public=False
            )

            org_id = request.query_params.get("org_id")
            if not org_id or str(opportunity.created_by.organizer_profile.id) != org_id:
                return CustomResponse(
                    message="Invalid organization ID",
                    status_code=rest_status.HTTP_400_BAD_REQUEST,
                    errors={
                        "redirect_url": f"{settings.FRONTEND_LOGIN_URL}?status=invalid_org"
                    },
                )

            session_token_key = f"registration_token_{opportunity_id}"
            stored_token = request.session.get(session_token_key)
            if not stored_token:
                request.session[session_token_key] = token
            elif stored_token != token:
                return CustomResponse(
                    message="Invalid or expired registration token",
                    status_code=rest_status.HTTP_400_BAD_REQUEST,
                    errors={
                        "redirect_url": f"{settings.FRONTEND_LOGIN_URL}?status=invalid_token"
                    },
                )

            request.session["opportunity_id"] = opportunity_id
            request.session["registration_token"] = token
            request.session["org_id"] = org_id

            if request.user.is_authenticated:
                registered_opportunities = request.session.get("registered_opportunities", [])
                if opportunity_id not in registered_opportunities:
                    registered_opportunities.append(opportunity_id)
                    request.session["registered_opportunities"] = registered_opportunities
                return CustomResponse(
                    data={
                        "opportunity_id": opportunity_id,
                        "user_id": request.user.id,
                        "redirect_url": f"{settings.FRONTEND_DASHBOARD_URL}?opportunity_id={opportunity_id}",
                    },
                    message="Successfully registered for the opportunity",
                    status_code=rest_status.HTTP_200_OK,
                )

            return CustomResponse(
                data={
                    "redirect_url": f"{settings.FRONTEND_LOGIN_URL}?opportunity_id={opportunity_id}&token={token}&org_id={org_id}"
                },
                message="Authentication required",
                status_code=rest_status.HTTP_200_OK,
            )

        except VolunteerOpportunity.DoesNotExist:
            return CustomResponse(
                message="Invalid registration link",
                status_code=rest_status.HTTP_404_NOT_FOUND,
                errors={"redirect_url": f"{settings.FRONTEND_LOGIN_URL}?status=invalid_link"},
            )


class AuthenticateUser(APIView):
    permission_classes = []

    def post(self, request):
        email = request.data.get("email")
        password = request.data.get("password")
        opportunity_id = request.session.get("opportunity_id")
        token = request.session.get("registration_token")
        org_id = request.session.get("org_id")

        opportunity = None
        if opportunity_id and token and org_id:
            try:
                opportunity = VolunteerOpportunity.objects.get(
                    id=opportunity_id,
                    created_by__organizer_profile__id=org_id,
                    is_public=False,
                )
                session_token_key = f"registration_token_{opportunity_id}"
                stored_token = request.session.get(session_token_key)
                if stored_token != token:
                    return CustomResponse(
                        message="Invalid or expired registration token",
                        status_code=rest_status.HTTP_400_BAD_REQUEST,
                        errors={
                            "redirect_url": f"{settings.FRONTEND_LOGIN_URL}?status=invalid_token"
                        },
                    )
            except VolunteerOpportunity.DoesNotExist:
                return CustomResponse(
                    message="Invalid opportunity",
                    status_code=rest_status.HTTP_404_NOT_FOUND,
                    errors={
                        "redirect_url": f"{settings.FRONTEND_LOGIN_URL}?status=invalid_opportunity"
                    },
                )

        try:
            user = CustomUser.objects.get(email=email)
            if check_password(password, user.password):
                user = authenticate(request, email=email, password=password)
                if user:
                    login(request, user)
                    if opportunity:
                        registered_opportunities = request.session.get(
                            "registered_opportunities", []
                        )
                        if opportunity_id not in registered_opportunities:
                            registered_opportunities.append(opportunity_id)
                            request.session[
                                "registered_opportunities"
                            ] = registered_opportunities
                    for key in ["opportunity_id", "registration_token", "org_id"]:
                        request.session.pop(key, None)
                    return CustomResponse(
                        data={
                            "user_id": user.id,
                            "opportunity_id": opportunity_id if opportunity else None,
                            "redirect_url": f"{settings.FRONTEND_DASHBOARD_URL}?opportunity_id={opportunity_id}"
                            if opportunity
                            else settings.FRONTEND_DASHBOARD_URL,
                        },
                        message="Logged in and registered for opportunity"
                        if opportunity
                        else "Logged in successfully",
                        status_code=rest_status.HTTP_200_OK,
                    )
                return CustomResponse(
                    message="Invalid credentials",
                    status_code=rest_status.HTTP_401_UNAUTHORIZED,
                    errors={
                        "redirect_url": f"{settings.FRONTEND_LOGIN_URL}?status=invalid_credentials"
                    },
                )
            return CustomResponse(
                message="Invalid password",
                status_code=rest_status.HTTP_401_UNAUTHORIZED,
                errors={
                    "redirect_url": f"{settings.FRONTEND_LOGIN_URL}?status=invalid_password"
                },
            )

        except CustomUser.DoesNotExist:
            serializer = UserSerializer(data={"email": email, "password": password})
            serializer.is_valid(raise_exception=True)
            user = serializer.save()
            user = authenticate(request, email=email, password=password)
            if user:
                login(request, user)
                if opportunity:
                    registered_opportunities = request.session.get(
                        "registered_opportunities", []
                    )
                    if opportunity_id not in registered_opportunities:
                        registered_opportunities.append(opportunity_id)
                        request.session["registered_opportunities"] = registered_opportunities
                for key in ["opportunity_id", "registration_token", "org_id"]:
                    request.session.pop(key, None)
                return CustomResponse(
                    data={
                        "user_id": user.id,
                        "opportunity_id": opportunity_id if opportunity else None,
                        "redirect_url": f"{settings.FRONTEND_DASHBOARD_URL}?opportunity_id={opportunity_id}"
                        if opportunity
                        else settings.FRONTEND_DASHBOARD_URL,
                    },
                    message="Registered and logged in successfully",
                    status_code=rest_status.HTTP_201_CREATED,
                )
            return CustomResponse(
                message="Registration failed",
                status_code=rest_status.HTTP_400_BAD_REQUEST,
                errors={
                    "redirect_url": f"{settings.FRONTEND_LOGIN_URL}?status=registration_failed"
                },
            )
