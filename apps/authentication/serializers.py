from __future__ import annotations

import random

from django.conf import settings
from django.contrib.auth import authenticate
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from apps.authentication.constants import UserType as ut
from apps.authentication.models import CustomUser as User
from apps.authentication.models import OTPVerification
from apps.authentication.models import TokenVerification
from apps.authentication.utils import send_account_activate_mail
from apps.authentication.utils import send_forgot_password_mail
from apps.base.constants import VerificationType as vt
from apps.collaboration.constants import OrgType as ot
from apps.collaboration.models import Organization
from apps.profile.models import Volunteer


class UserSerializer(serializers.ModelSerializer):
    """
    Serializer for the CustomUser model, used for user registration.
    Handles user creation, including setting the user as inactive,
    sending an account activation email, and creating an Organization
    when user_type is ORGANIZATIONS.
    """

    user_type = serializers.ChoiceField(choices=ut.choices, required=True)

    # Organization-related fields for the case when user_type is 'ORGANIZATIONS'
    org_name = serializers.CharField(max_length=255, required=False)
    org_description = serializers.CharField(required=False, allow_blank=True)
    org_website = serializers.URLField(required=False, allow_blank=True)
    org_email = serializers.EmailField(required=False, allow_blank=True)
    org_phone_number = serializers.CharField(max_length=15, required=False, allow_blank=True)
    org_address = serializers.CharField(required=False, allow_blank=True)
    org_country = serializers.CharField(max_length=100, required=False, allow_blank=True)
    org_state = serializers.CharField(max_length=100, required=False, allow_blank=True)
    org_city = serializers.CharField(max_length=100, required=False, allow_blank=True)
    org_postal_code = serializers.CharField(max_length=20, required=False, allow_blank=True)
    org_type = serializers.ChoiceField(choices=ot.choices, required=False)

    class Meta:
        model = User
        fields = [
            "first_name",
            "last_name",
            "dob",
            "email",
            "password",
            "user_type",
            "org_name",
            "org_description",
            "org_email",
            "org_website",
            "org_phone_number",
            "org_address",
            "org_country",
            "org_state",
            "org_city",
            "org_postal_code",
            "org_type",
        ]
        extra_kwargs = {"password": {"write_only": True}}

    def validate(self, attrs):
        """
        Validate the user data before creating a new user.

        - Checks if a user with the provided email already exists.
        - Generates a unique username based on the email prefix.
        """
        email = attrs.get("email")
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError(f"User already exists with the email '{email}'")

        user_type = attrs.get("user_type")

        if user_type == ut.ORGANIZATIONS:
            org_email = attrs.get("org_email")
            if Organization.objects.filter(email=org_email).exists():
                raise serializers.ValidationError(
                    f"An organization with the email '{org_email}' already exists."
                )
            # Check that required organization fields are provided
            missing_fields = []
            required_fields = ["org_name", "org_type", "org_email", "org_phone_number"]
            for field in required_fields:
                if not attrs.get(field):
                    missing_fields.append(field)

            if missing_fields:
                raise serializers.ValidationError(
                    f"Missing required organization fields: {', '.join(missing_fields)}"
                )

        username = email.split("@")[0]
        rand_digit = ""
        while True:
            # Generate a unique username
            potential_username = username + rand_digit
            if not User.objects.filter(username=potential_username).exists():
                username = potential_username
                break
            rand_digit = str(random.randint(100, 999))

        attrs["username"] = username
        return super().validate(attrs)

    def create(self, validated_data):
        """
        Create a new user with the provided validated data.
        - Sets the user as inactive.
        - Sends an account activation email.
        - Creates an Organization if the user_type is ORGANIZATIONS.
        """
        user_type = validated_data.get("user_type")

        # Organization-related fields (only when user_type is ORGANIZATIONS)
        org_data = {
            "org_name": validated_data.get("org_name"),
            "org_description": validated_data.get("org_description", None),
            "org_website": validated_data.get("org_website", None),
            "org_email": validated_data.get("org_email", None),
            "org_phone_number": validated_data.get("org_phone_number", None),
            "org_address": validated_data.get("org_address", None),
            "org_country": validated_data.get("org_country", None),
            "org_state": validated_data.get("org_state", None),
            "org_city": validated_data.get("org_city", None),
            "org_postal_code": validated_data.get("org_postal_code", None),
            "org_type": validated_data.get("org_type"),
        }

        for key in org_data:
            if key in validated_data:
                validated_data.pop(key)

        validated_data["is_active"] = False
        user = User.objects.create_user(**validated_data)
        send_account_activate_mail(user)

        # Conditionally create Volunteer or Organization based on user_type
        if user_type == ut.VOLUNTEERS:
            Volunteer.objects.create(user=user)
        elif user_type == ut.ORGANIZATIONS:
            # Create the Organization instance with the organization data
            Organization.objects.create(
                name=org_data["org_name"],
                org_type=org_data["org_type"],
                about=org_data["org_description"],
                email=org_data["org_email"],
                website=org_data["org_website"],
                phone_number=org_data["org_phone_number"],
                address=org_data["org_address"],
                country=org_data["org_country"],
                state=org_data["org_state"],
                city=org_data["org_city"],
                postal_code=org_data["org_postal_code"],
                creator=user,
            )

        return user


class BaseEmailSerializer(serializers.Serializer):
    """
    Base serializer for handling email validation.
    Used as a parent class for serializers that require email validation.
    """

    email = serializers.EmailField(required=True)

    def validate(self, attrs):
        """
        Validate the email and check if the user exists and is active.

        - If the user is inactive, sends an account activation email.
        """
        email = attrs.get("email")
        user = User.objects.filter(email=email).last()
        if not user:
            raise ValidationError(f"User with email '{email}' does not exist")
        if not user.is_active:
            send_account_activate_mail(user)
            message = (
                "OTP is sent to the email address."
                if settings.AUTHENTICATION_METHOD == "OTP"
                else "Account activation link is sent to the email address."
            )
            raise ValidationError(f"User with email '{email}' is not active. {message}")
        attrs["user"] = user
        return attrs


class LoginSerializer(BaseEmailSerializer):
    """
    Serializer for handling user login.
    Validates user credentials and authenticates the user.
    """

    password = serializers.CharField(required=True)

    def validate(self, attrs):
        """
        Validate user credentials and handle the login process.

        - Authenticates the user.
        - If authentication fails, raises an error.
        """
        attrs = super().validate(attrs)
        user: User = attrs.get("user")
        password = attrs.get("password")

        # Check if the user's identity is verified
        if not user.identity_verified:
            raise ValidationError(
                "Your identity is not verified. Please verify your identity."
            )

        credentials = {"username": user.email, "password": password}
        user = authenticate(request=None, **credentials)

        if not user:
            raise ValidationError("Invalid password.")

        return attrs


class ForgotPasswordSerializer(BaseEmailSerializer):
    """
    Serializer for handling the forgot password process.
    Sends a forgot password email to the user.
    """

    def validate(self, attrs):
        """
        Validate the email and send a forgot password email.
        """
        attrs = super().validate(attrs)
        user = attrs.pop("user")
        send_forgot_password_mail(user)
        return attrs


class ChangePasswordSerializer(BaseEmailSerializer):
    """
    Serializer for handling password change requests.
    Validates the token or OTP and resets the user's password.
    """

    old_password = serializers.CharField(required=False)
    otp_or_token = serializers.CharField(required=False)
    password = serializers.CharField(required=True)

    def validate(self, attrs):
        """
        Validate the token or OTP and reset the user's password.

        - Checks if the token or OTP is valid and not expired.
        - Marks the token or OTP as used after a successful password reset.
        """
        attrs = super().validate(attrs)
        old_password = attrs.get("old_password")
        otp_or_token = attrs.get("otp_or_token")
        password = attrs.get("password")
        user: User = attrs.get("user")

        # Check if old_password is provided
        if old_password:
            # Validate the old password
            if not user.check_password(old_password):
                raise ValidationError("The old password is incorrect.")

            # Skip OTP or token validation when old_password is provided
            user.set_password(password)
            user.save()
            return attrs

        method = settings.AUTHENTICATION_METHOD

        klass = OTPVerification if method == "OTP" else TokenVerification
        attr = "otp" if method == "OTP" else "token"

        instance = klass.objects.filter(
            user=user,
            **{attr: otp_or_token},
            verification_type=vt.FORGOT_PASSWORD,
            is_used=False,
        ).first()

        if not instance or instance.is_expired():
            raise ValidationError(f"{attr.capitalize()} is expired, please try again")

        # Mark the OTP or token as used
        instance.is_used = True
        instance.save()

        # Update user's password
        user.set_password(password)
        user.save()

        return attrs


class VerifyAccountOTPSerializer(serializers.Serializer):
    """
    Serializer for handling OTP verification during account activation.
    Validates the OTP provided by the user.
    """

    email = serializers.EmailField(required=True)
    otp = serializers.CharField(max_length=6, required=True)

    def validate(self, attrs):
        """
        Validate the OTP provided by the user.

        - Checks if the OTP is valid and not expired.
        - Marks the OTP as used after successful verification.
        """
        email = attrs.get("email")
        user = User.objects.filter(email=email).last()
        if not user:
            raise ValidationError(f"User with email '{email}' does not exist")

        otp = attrs.get("otp")
        otp_db = OTPVerification.objects.filter(
            otp=otp,
            user=user,
            verification_type=vt.ACCOUNT_ACTIVATION,
        ).last()

        if not otp_db:
            raise ValidationError("Invalid OTP provided")

        if otp_db.is_expired():
            raise ValidationError(f"'{otp_db.otp}' OTP is expired, please try again")

        # Mark the OTP as used
        otp_db.is_used = True
        otp_db.save()

        return attrs


class ProfilePictureSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["profile_picture"]


class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "phone_number",
            "user_type",
            "identity_verified",
            "profile_picture",
        ]
        read_only_fields = ["user_type", "identity_verified"]
