from __future__ import annotations

from django.conf import settings
from django.shortcuts import redirect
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
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.authentication.models import CustomUser as User
from apps.authentication.models import TokenVerification
from apps.authentication.serializers import ChangePasswordSerializer
from apps.authentication.serializers import ForgotPasswordSerializer
from apps.authentication.serializers import LoginSerializer
from apps.authentication.serializers import ProfilePictureSerializer
from apps.authentication.serializers import UserProfileSerializer
from apps.authentication.serializers import UserSerializer
from apps.authentication.serializers import VerifyAccountOTPSerializer
from apps.authentication.utils import send_account_activate_mail
from apps.base.constants import VerificationType as vt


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

    @swagger_auto_schema(
        tags=["Register"],
        manual_parameters=[
            openapi.Parameter(
                "email",
                openapi.IN_QUERY,
                description="Email Address",
                type=openapi.TYPE_STRING,
                format=openapi.FORMAT_EMAIL,
            ),
        ],
    )
    @action(
        methods=["POST"],
        detail=False,
        url_name="resend_otp_or_token",
        url_path="resend_otp_or_token",
    )
    def resend_otp_or_token(self, request, *args, **kwargs):
        """
        Resend OTP or account activation link to the
        user's email based on the configured method.
        """
        email = self.request.data.get("email")
        user = User.objects.filter(email=email).first()

        if not user:
            raise ValidationError({"message": f"User with email '{email}' does not exist"})

        if user.is_active:
            raise ValidationError({"message": "User is already active."})

        send_account_activate_mail(user)
        if settings.AUTHENTICATION_METHOD == "OTP":
            message = "OTP has been sent to the email address."
        else:
            message = "Account activation link has been sent to the email address."
        return Response({"message": message})

    @swagger_auto_schema(
        request_body=VerifyAccountOTPSerializer,
        tags=["Register"],
    )
    @action(methods=["POST"], detail=False, url_name="verify_otp", url_path="verify_otp")
    def verify_otp(self, request, *args, **kwargs):
        """
        Verify the OTP provided by the user and activate their account.

        Returns:
            Response: Returns the user's data and authentication token
            upon successful verification.
        """
        if settings.AUTHENTICATION_METHOD != "OTP":
            raise ValidationError("Invalid Request.")

        serializer = VerifyAccountOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = User.objects.get(email=request.data["email"])

        user.is_active = True
        user.save()

        # Delete existing token and generate a new one
        Token.objects.filter(user=user).delete()
        auth_token = Token.objects.create(user=user)

        user_data = UserSerializer(instance=user).data
        user_data["auth_token"] = auth_token.key

        return Response(
            {"message": "Account activated successfully.", "data": user_data},
            status=status.HTTP_200_OK,
        )

    @swagger_auto_schema(
        tags=["Register"],
    )
    @action(
        detail=False,
        methods=["GET"],
        url_path=r"verify/(?P<token>.+)",
        url_name="verify_token",
    )
    def verify_token(self, request, token=None):
        """
        Activate the user account if the provided token is valid and not expired.

        Args:
            token (str): The token for account activation.

        Returns:
            Response: Redirects to the login page if successful,
            or returns an error if the token is invalid or expired.
        """
        instance = TokenVerification.objects.filter(
            token=token,
            verification_type=vt.ACCOUNT_ACTIVATION,
            is_used=False,
        ).first()

        if not instance or instance.is_expired():
            return redirect(f"{settings.FRONTEND_HOST}/token_expired")

        user = instance.user

        # Activate the user and mark the token as used
        user.is_active = True
        user.save()
        instance.is_used = True
        instance.save()

        # Redirect to the frontend login page after successful activation
        return redirect(f"{settings.FRONTEND_HOST}/login")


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
        # If old_password is provided, the user must be authenticated
        if "old_password" in request.data:
            self.permission_classes = [IsAuthenticated]
        else:
            self.permission_classes = [AllowAny]
        self.check_permissions(request)

        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        return Response(
            {"message": "Password updated successfully."}, status=status.HTTP_200_OK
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
