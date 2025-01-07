from __future__ import annotations

from django.conf import settings
from django.http.request import QueryDict
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import mixins
from rest_framework import status
from rest_framework import viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.authentication.models import CustomUser as User
from apps.authentication.serializers import ChangePasswordSerializer
from apps.authentication.serializers import ForgotPasswordSerializer
from apps.authentication.serializers import LoginSerializer
from apps.authentication.serializers import ProfilePictureSerializer
from apps.authentication.serializers import ResendOtpSerializer
from apps.authentication.serializers import UserProfileSerializer
from apps.authentication.serializers import UserSerializer
from apps.authentication.serializers import VerifyAccountOTPSerializer


class RegistrationViewSet(viewsets.GenericViewSet, mixins.CreateModelMixin):
    """
    ViewSet for handling user registration and account activation.
    """

    permission_classes = [AllowAny]
    queryset = User.objects.all()
    serializer_class = UserSerializer

    @swagger_auto_schema(
        request_body=UserSerializer,
        tags=["Register"],
    )
    def create(self, request, *args, **kwargs):
        """
        Handle user registration and send an OTP
        or account activation link based on the configured method.
        """
        response = super().create(request, *args, **kwargs)

        if settings.AUTHENTICATION_METHOD == "OTP":
            message = "OTP has been sent to the email address."
        else:
            message = "Account activation link has been sent to the email address."
        response.data = {"message": message}
        return response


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
            Response: A success message with the user's data and authentication token.
        """
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = serializer.validated_data["user"]

        # Delete existing token and generate a new one
        Token.objects.filter(user=user).delete()
        auth_token = Token.objects.create(user=user)

        user_data = UserSerializer(instance=user).data
        user_data["auth_token"] = auth_token.key

        return Response(
            {"message": "Login successful.", "data": user_data},
            status=status.HTTP_200_OK,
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
        serializer.is_valid(raise_exception=True)

        if settings.AUTHENTICATION_METHOD == "OTP":
            message = "Please check your email for the OTP."
        else:
            message = "Please check your email for the password reset link."

        return Response({"message": message}, status=status.HTTP_200_OK)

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
        serializer.is_valid(raise_exception=True)

        return Response(
            {"message": "Password updated successfully."},
            status=status.HTTP_200_OK,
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
        serializer.is_valid(raise_exception=True)
        if settings.AUTHENTICATION_METHOD == "OTP":
            message = "OTP has been sent to the email address."
        else:
            message = "Account activation link has been sent to the email address."
        return Response({"status": True, "message": message})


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
            required=["email", "type", "otp"],  # Specify required fields if applicable
        ),
    )
    def post(self, request, *args, **kwargs):
        """
        Verify the OTP provided by the user and activate their account.

        Returns:
            Response: Returns the user's data and authentication token
            upon successful verification.
        """

        if settings.AUTHENTICATION_METHOD != "OTP":
            raise ValidationError("Invalid Request.")

        data = request.data.copy()
        new_data = {
            "verify_type": data.get("type"),
            "email": data.get("email"),
            "otp": data.get("otp"),
        }
        serializer = VerifyAccountOTPSerializer(data=new_data)
        serializer.is_valid(raise_exception=True)

        response_data = {"token": serializer.token, "user_id": serializer.user_id}

        return Response(
            {
                "status": True,
                "message": "OPT verified successfully.",
                "data": response_data,
            },
            status=status.HTTP_200_OK,
        )


class ProfilePictureUpdateViewSet(viewsets.ModelViewSet):
    """
    ViewSet for updating the profile picture of the authenticated user.
    """

    serializer_class = ProfilePictureSerializer
    parser_classes = (MultiPartParser,)
    http_method_names = ["get", "patch"]
    lookup_field = "id"

    def get_queryset(self):
        """
        Return the authenticated user's instance as a queryset.
        """
        return User.objects.filter(id=self.request.user.id)


class UserProfileViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing user profiles for the authenticated user.
    """

    serializer_class = UserProfileSerializer
    parser_classes = (MultiPartParser,)
    http_method_names = ["get", "put", "patch"]
    lookup_field = "id"

    def get_queryset(self):
        """
        Return the authenticated user's instance as a queryset.
        """
        return User.objects.filter(id=self.request.user.id)
