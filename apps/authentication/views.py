from __future__ import annotations

import requests
from django.conf import settings
from django.http.request import QueryDict
from django.shortcuts import redirect
from django.utils.http import urlencode
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import generics
from rest_framework import mixins
from rest_framework import serializers
from rest_framework import status
from rest_framework import viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from apps.authentication.models import CustomUser as User
from apps.authentication.models import Interest  # noqa
from apps.authentication.serializers import AccountInfoSerializer
from apps.authentication.serializers import ChangePasswordSerializer
from apps.authentication.serializers import CheckUserSerializer
from apps.authentication.serializers import ForgotPasswordSerializer
from apps.authentication.serializers import LoginSerializer
from apps.authentication.serializers import ResendOtpSerializer
from apps.authentication.serializers import SocialAuthSerializer
from apps.authentication.serializers import UserSerializer
from apps.authentication.serializers import VerifyAccountOTPSerializer
from apps.base.response import CustomResponse

# from apps.authentication.serializers import InterestSerializer


class RegistrationViewSet(viewsets.GenericViewSet, mixins.CreateModelMixin):
    """
    ViewSet for handling user registration and account activation.
    """

    permission_classes = [AllowAny]
    queryset = User.objects.all()
    serializer_class = UserSerializer
    # parser_classes = [MultiPartParser, FormParser]

    @swagger_auto_schema(
        request_body=UserSerializer,
        tags=["Register"],
    )
    def create(self, request, *args, **kwargs):
        """
        Handle user registration and send an OTP or account activation link
        based on the configured method.
        """
        try:
            response = super().create(request, *args, **kwargs)
        except ValidationError as e:
            return CustomResponse(
                data=None,
                message="Registration failed.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        message = "Registration successful."
        return CustomResponse(
            data=response.data,
            message=message,
            status_code=status.HTTP_201_CREATED,
        )


class LoginViewSet(viewsets.ViewSet):
    """
    ViewSet for handling user login, verification, and password reset.

    Methods:
        login(): Initiates the login process by validating the credentials and issuing a token.
        forgot_password(): Sends a password reset link or OTP to the user's email.
        change_password(): Resets the user's password using a valid token.
    """

    permission_classes = [AllowAny]

    @swagger_auto_schema(request_body=LoginSerializer, tags=["Auth"])
    @action(methods=["POST"], detail=False, url_name="login", url_path="login")
    def login(self, request, *args, **kwargs):
        """
        Handle the login process by validating the credentials provided.

        Returns:
            Response: A success message with the user's data and authentication token,
                    or a custom error response on failure.
        """
        serializer = LoginSerializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except Exception:
            # Return a custom error response with the validation errors.
            return CustomResponse(
                data=None,
                message="Login failed.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=serializer.errors,
            )

        user = serializer.validated_data["user"]

        # Delete existing token and generate a new one
        Token.objects.filter(user=user).delete()
        auth_token = Token.objects.create(user=user)

        user_data = UserSerializer(instance=user).data
        user_data["auth_token"] = auth_token.key

        return CustomResponse(
            data={"message": "Login successful.", "data": user_data},
            status_code=status.HTTP_200_OK,
        )

    @swagger_auto_schema(request_body=ForgotPasswordSerializer, tags=["Auth"])
    @action(
        methods=["POST"],
        detail=False,
        url_name="forgot-password",
        url_path="forgot-password",
    )
    def forgot_password(self, request, *args, **kwargs):
        """
        Handle forgot password requests by sending a password reset link
        or OTP to the user's email.
        """
        serializer = ForgotPasswordSerializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except Exception:
            return CustomResponse(
                data=None,
                message="Forgot password failed.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=serializer.errors,
            )

        if settings.AUTHENTICATION_METHOD == "OTP":
            message = "Please check your email for the OTP."
        else:
            message = "Please check your email for the password reset link."

        return CustomResponse(message=message, status_code=status.HTTP_200_OK)

    @swagger_auto_schema(request_body=ChangePasswordSerializer, tags=["Auth"])
    @action(
        methods=["POST"],
        detail=False,
        url_name="change-password",
        url_path="change-password",
    )
    def change_password(self, request, *args, **kwargs):
        """
        Handle password change requests by validating the token and
        updating the user's password.

        Returns:
            Response: A success message indicating the password was updated successfully.
        """
        serializer = ChangePasswordSerializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except Exception:
            return CustomResponse(
                data=None,
                message="Change password failed.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=serializer.errors,
            )

        return CustomResponse(
            message="Password updated successfully.", status_code=status.HTTP_200_OK
        )


class ResendOtpApiView(APIView):
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        tags=["Register"],
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "email": openapi.Schema(
                    type=openapi.TYPE_STRING,
                    format=openapi.FORMAT_EMAIL,
                    description="Email Address",
                ),
                "type": openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description="Resend OTP Type",
                    enum=["password", "register"],  # Add your enum values here
                ),
            },
            required=["email", "type"],  # Specify required fields if needed
        ),
    )
    def post(self, request, *args, **kwargs):
        """
        Resend OTP or account activation link to the
        user's email based on the configured method.
        """

        if isinstance(request.data, QueryDict):
            data = request.data.dict()
        else:
            data = request.data.copy()

        data["resend_type"] = data.pop("type")
        serializer = ResendOtpSerializer(data=data)
        try:
            serializer.is_valid(raise_exception=True)
        except Exception:
            return CustomResponse(
                data=None,
                message="Resend OTP failed.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=serializer.errors,
            )
        if settings.AUTHENTICATION_METHOD == "OTP":
            message = "OTP has been sent to the email address."
        else:
            message = "Account activation link has been sent to the email address."
        return CustomResponse(message=message, status_code=status.HTTP_200_OK)


class VerifyOtpApiView(APIView):
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        tags=["Register"],
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "email": openapi.Schema(
                    type=openapi.TYPE_STRING,
                    format=openapi.FORMAT_EMAIL,
                    description="Email Address",
                ),
                "type": openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description="Verify OTP Type",
                    enum=["password", "register"],
                ),
                "otp": openapi.Schema(type=openapi.TYPE_STRING, description="OTP"),
            },
            required=["email", "type", "otp"],
        ),
    )
    def post(self, request, *args, **kwargs):
        """
        Verify the OTP provided by the user and activate their account.

        Returns:
            Response: Returns the user's data and
                      authentication token upon successful verification,
                      or a custom error response if validation fails.
        """
        if settings.AUTHENTICATION_METHOD != "OTP":
            return CustomResponse(
                data=None,
                message="Invalid Request.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors={"detail": "Invalid Request."},
            )

        data = request.data.copy()
        new_data = {
            "verify_type": data.get("type"),
            "email": data.get("email"),
            "otp": data.get("otp"),
        }
        serializer = VerifyAccountOTPSerializer(data=new_data)
        try:
            serializer.is_valid(raise_exception=True)
        except Exception:
            return CustomResponse(
                data=None,
                message="OTP verification failed.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=serializer.errors,
            )

        response_data = {"token": serializer.token, "user_id": serializer.user_id}
        return CustomResponse(
            message="OTP verified successfully.",
            data=response_data,
            status_code=status.HTTP_200_OK,
        )


class AccountInfoView(generics.RetrieveUpdateAPIView):
    """
    API view to retrieve or update account information for the current user.
    Exposed fields:
      - profile_pic
      - first_name
      - last_name
      - full_name (computed)
      - email
      - phone_number
    Non-editable fields:
      - password
      - manual_id
    """

    serializer_class = AccountInfoSerializer

    def get_object(self):
        # Returns the currently authenticated user.
        return self.request.user

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return CustomResponse(
            data=serializer.data,
            message="Account information retrieved",
            status_code=status.HTTP_200_OK,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return CustomResponse(
            data=serializer.data,
            message="Account information updated",
            status_code=status.HTTP_200_OK,
        )


class SocialAuthAPIView(APIView):
    """
    API endpoint to handle social authentication.
    Accepts: first_name, last_name, email, profile_pic,
             social_media_id, social_media_provider.
    Returns: User details with 'is_new_user' flag, manual_id, and token.
    """

    permission_classes = [AllowAny]

    @swagger_auto_schema(
        request_body=SocialAuthSerializer,
        tags=["Auth"],
    )
    def post(self, request, *args, **kwargs):
        print(request.data)
        serializer = SocialAuthSerializer(data=request.data, context={"request": request})
        try:
            if serializer.is_valid(
                raise_exception=True
            ):  # Raises a ValidationError if invalid
                user = serializer.save()
                token, _ = Token.objects.get_or_create(user=user)  # Get or create token
                user_data = SocialAuthSerializer(user).data
                user_data["token"] = token.key
                return CustomResponse(
                    data={"user": user_data},
                    message="Social authentication successful. Welcome!",
                    status_code=status.HTTP_200_OK,
                )

        except serializers.ValidationError as e:  # Handles validation errors
            return CustomResponse(
                errors=e.detail,  # Returns the specific validation errors
                message="Validation Error",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        except Exception as e:  # Handles any unexpected errors
            return CustomResponse(
                errors={"error": str(e)},
                message="Something went wrong, please try again.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class CheckUserAPIView(APIView):
    """
    API to check if a user exists in the database.
    Accepts: { "email": "user@example.com" }
    Returns: { "email": "user@example.com", "is_new_user": true/false }
    """

    permission_classes = [AllowAny]

    @swagger_auto_schema(
        request_body=CheckUserSerializer,
        tags=["Auth"],
    )
    def post(self, request, *args, **kwargs):
        serializer = CheckUserSerializer(data=request.data)
        if serializer.is_valid():
            return CustomResponse(
                data=serializer.validated_data,
                message="User check completed.",
                status_code=status.HTTP_200_OK,
            )
        return CustomResponse(
            errors=serializer.errors,
            message="Validation error.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )


class LinkedInLoginView(APIView):
    """
    Step 1: Redirect users to LinkedIn Authorization URL
    """

    permission_classes = [AllowAny]

    def get(self, request):
        params = {
            "response_type": "code",
            "client_id": settings.SOCIAL_AUTH_LINKEDIN_OAUTH2_KEY,
            "redirect_uri": settings.LINKEDIN_REDIRECT_URI,
            "scope": "openid profile email w_member_social",
        }
        auth_url = f"{settings.LINKEDIN_AUTH_URL}?{urlencode(params)}"
        return redirect(auth_url)


class LinkedInCallbackView(APIView):
    """
    Step 2: Handle LinkedIn OAuth 2.0 Callback via POST
    """

    permission_classes = [AllowAny]

    def post(self, request):
        code = request.data.get("code")
        print("code: ", code)
        if not code:
            return CustomResponse(
                message="Authorization code not provided",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors={"code": "Missing authorization code"},
            )

        # Step 3: Exchange Authorization Code for Access Token
        token_data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": settings.LINKEDIN_REDIRECT_URI,
            "client_id": settings.SOCIAL_AUTH_LINKEDIN_OAUTH2_KEY,
            "client_secret": settings.SOCIAL_AUTH_LINKEDIN_OAUTH2_SECRET,
        }

        print("token_data: ", token_data)
        token_response = requests.post(
            settings.LINKEDIN_TOKEN_URL,
            data=token_data,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        print("token_response: ", token_response)

        if token_response.status_code != 200:
            return CustomResponse(
                message="Failed to get access token",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=token_response.json(),
            )

        token_json = token_response.json()
        print("token_json: ", token_json)
        access_token = token_json.get("access_token")
        if not access_token:
            return CustomResponse(
                message="Access token not received",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors={"token_response": token_json},
            )

        # Step 4: Fetch LinkedIn User Info (Profile + Email)
        headers = {"Authorization": f"Bearer {access_token}"}
        userinfo_response = requests.get(settings.LINKEDIN_USERINFO_URL, headers=headers)

        if userinfo_response.status_code != 200:
            return CustomResponse(
                message="Failed to fetch user data",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=userinfo_response.json(),
            )

        userinfo_json = userinfo_response.json()
        if "sub" not in userinfo_json:
            return CustomResponse(
                message="Invalid user data received",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors={"user_info": userinfo_json},
            )

        return CustomResponse(
            message="Login successful",
            status_code=status.HTTP_200_OK,
            data={
                "linkedin_id": userinfo_json.get("sub", ""),
                "name": userinfo_json.get("name", ""),
                "first_name": userinfo_json.get("given_name", ""),
                "last_name": userinfo_json.get("family_name", ""),
                "email": userinfo_json.get("email", ""),
                "email_verified": userinfo_json.get("email_verified", False),
                "picture": userinfo_json.get("picture", ""),
                "locale": userinfo_json.get("locale", ""),
                "access_token": access_token,
            },
        )


# class LinkedInCallbackView(APIView):
#     permission_classes = [AllowAny]

#     def get(self, request):
#         code = request.GET.get("code")
#         if not code:
#             return CustomResponse(
#                 message="Authorization code not provided",
#                 status_code=status.HTTP_400_BAD_REQUEST,
#                 errors={"code": "Missing authorization code"},
#             )

#         token_data = {
#             "grant_type": "authorization_code",
#             "code": code,
#             "redirect_uri": settings.LINKEDIN_REDIRECT_URI,
#             "client_id": settings.SOCIAL_AUTH_LINKEDIN_OAUTH2_KEY,
#             "client_secret": settings.SOCIAL_AUTH_LINKEDIN_OAUTH2_SECRET,
#         }

#         token_response = requests.post(
#             settings.LINKEDIN_TOKEN_URL,
#             data=token_data,
#             headers={"Content-Type": "application/x-www-form-urlencoded"},
#         )

#         if token_response.status_code != 200:
#             return CustomResponse(
#                 message="Failed to get access token",
#                 status_code=status.HTTP_400_BAD_REQUEST,
#                 errors=token_response.json(),
#             )

#         token_json = token_response.json()
#         access_token = token_json.get("access_token")
#         if not access_token:
#             return CustomResponse(
#                 message="Access token not received",
#                 status_code=status.HTTP_400_BAD_REQUEST,
#                 errors={"token_response": token_json},
#             )

#         return CustomResponse(
#             message="Token retrieved successfully",
#             status_code=status.HTTP_200_OK,
#             data={"access_token": access_token},
#         )


# class InterestViewSet(viewsets.ModelViewSet):
#     """
#     ViewSet for handling CRUD operations for the Interest model.
#     """
#     queryset = Interest.objects.all()
#     serializer_class = InterestSerializer
#     permission_classes = [IsAuthenticated]
#     pagination_class = CustomPagination
#     filter_backends = [filters.SearchFilter]
#     search_fields = ['name']
