from __future__ import annotations

import random

from django.conf import settings
from django.contrib.auth import authenticate
from django.utils.timezone import now
from rest_framework import serializers
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import ValidationError

from .constants import UserType
from apps.authentication.models import CustomUser as User
from apps.authentication.models import generate_manual_id
from apps.authentication.models import Interest
from apps.authentication.models import OTPVerification
from apps.authentication.models import TokenVerification
from apps.authentication.utils import send_account_activate_mail
from apps.authentication.utils import send_forgot_password_mail
from apps.base.constants import VerificationType as vt
from apps.base.models import MasterChoice
from apps.base.serializers import MasterChoiceSerializer
from apps.organizationprofile.models import OrganizationDocument
from apps.organizationprofile.models import OrganizationProfile
from apps.volunteerprofile.models import VolunteerProfile


class UserSerializer(serializers.ModelSerializer):
    # Accept profile_pic in the request and include its absolute URL in the response.
    profile_pic = serializers.ImageField(required=False)
    # Include is_social_login from the CustomUser model (read-only)
    is_social_login = serializers.BooleanField(read_only=True)

    # Write-only field to optionally accept volunteer's is_verified status
    volunteer_is_verified = serializers.BooleanField(required=False, write_only=True)
    # Read-only field to output volunteer profile's is_verified status in the response
    is_verified = serializers.SerializerMethodField(read_only=True)

    # Extra fields for volunteer details (write_only)
    user_type = serializers.ChoiceField(
        choices=UserType.choices,
        required=False,
    )
    nickname = serializers.CharField(required=False, write_only=True)
    gender = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="gender"),
        write_only=True,
        required=False,
    )
    gender_display = serializers.SerializerMethodField()

    organization_id = serializers.IntegerField(write_only=True, required=False)

    # Extra fields for organizer details (write_only)
    organizer_type = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="org_type"),
        write_only=True,
        required=False,
    )
    organizer_type_display = serializers.SerializerMethodField()
    registration_number = serializers.CharField(required=False, write_only=True)
    license_number = serializers.CharField(required=False, write_only=True)
    documents = serializers.ListField(
        child=serializers.FileField(), required=False, write_only=True
    )
    latitude = serializers.FloatField(required=False)
    longitude = serializers.FloatField(required=False)

    class Meta:
        model = User
        fields = [
            "id",
            "first_name",
            "last_name",
            "dob",
            "email",
            "password",
            "phone_number",
            "profile_pic",
            "is_social_login",
            "is_verified",
            "volunteer_is_verified",
            "user_type",
            "nickname",
            "gender",
            "gender_display",
            "organization_id",
            "organizer_type",
            "organizer_type_display",
            "registration_number",
            "license_number",
            "documents",
            "latitude",
            "longitude",
        ]
        extra_kwargs = {
            "password": {"write_only": True, "required": False},
            "first_name": {"required": False},
            "last_name": {"required": False},
            "dob": {"required": False},
            "email": {"required": False},
            "phone_number": {"required": False},
            "profile_pic": {"required": False},
        }

    def get_gender_display(self, obj):
        """Return the serialized gender details from VolunteerProfile."""
        if hasattr(obj, "volunteer_profile") and obj.volunteer_profile._gender:
            return MasterChoiceSerializer(obj.volunteer_profile._gender).data
        return None

    def get_organizer_type_display(self, obj):
        """Return the serialized `_organizer_type` details from OrganizationProfile."""
        if hasattr(obj, "organizer_profile") and obj.organizer_profile._organizer_type:
            return MasterChoiceSerializer(obj.organizer_profile._organizer_type).data
        return None

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        request = self.context.get("request")
        if instance.is_social_login:
            if instance.profile_pic:
                ret["profile_pic"] = (
                    request.build_absolute_uri(instance.profile_pic.url)
                    if request
                    else instance.profile_pic.url
                )
            elif instance.social_profile_pic_url:
                ret["profile_pic"] = instance.social_profile_pic_url  # Use social profile URL
        else:
            # For normal login, always return profile_pic if available
            if instance.profile_pic:
                ret["profile_pic"] = (
                    request.build_absolute_uri(instance.profile_pic.url)
                    if request
                    else instance.profile_pic.url
                )
        # Only include is_verified for volunteer users
        if instance.user_type != UserType.VOLUNTEERS:
            ret.pop("is_verified", None)
        return ret

    def get_is_verified(self, obj):
        """Return the flag from the volunteer profile if the user is a volunteer."""
        if obj.user_type == UserType.VOLUNTEERS and hasattr(obj, "volunteer_profile"):
            return obj.volunteer_profile.is_verified
        return None

    def validate(self, attrs):
        # Check for duplicate email and generate a unique username if email is provided.
        email = attrs.get("email")
        if not email:
            raise ValidationError("Email is required")

        if email and User.objects.filter(email=email).exists():
            raise ValidationError(f"User already exists with the email '{email}'")

        if email:
            username = email.split("@")[0]
            rand_digit = ""
            while True:
                potential_username = username + rand_digit
                if not User.objects.filter(username=potential_username).exists():
                    username = potential_username
                    break
                rand_digit = str(random.randint(100, 999))
            attrs["username"] = username

        return super().validate(attrs)

    def create(self, validated_data):
        # Extract custom fields from validated_data.
        user_type = validated_data.pop("user_type", None)
        nickname = validated_data.pop("nickname", None)
        gender = validated_data.pop("gender", None)
        organization_id = validated_data.pop("organization_id", None)
        organizer_type = validated_data.pop("organizer_type", None)
        latitude = validated_data.pop("latitude", None)
        longitude = validated_data.pop("longitude", None)
        registration_number = validated_data.pop("registration_number", None)
        license_number = validated_data.pop("license_number", None)
        documents = validated_data.pop("documents", [])
        # Pop volunteer_is_verified if provided; default to False if not.
        volunteer_is_verified = validated_data.pop("volunteer_is_verified", False)
        validated_data["is_active"] = False

        # Create the user instance.
        user = User.objects.create_user(**validated_data, user_type=user_type)
        user.manual_id = generate_manual_id()
        user.save()

        # Create associated profiles based on the user_type.
        if user_type == UserType.VOLUNTEERS:
            VolunteerProfile.objects.create(
                user=user,
                nickname=nickname,
                _gender=gender,
                is_verified=volunteer_is_verified,
                organization=organization_id,
                is_public=True,
            )
        elif user_type == UserType.ORGANIZATIONS:
            organizer_profile = OrganizationProfile.objects.create(
                user=user,
                _organizer_type=organizer_type,
                registration_number=registration_number,
                license_number=license_number,
                latitude=latitude,
                longitude=longitude,
            )
            # Create OrganizerDocument instances if documents are provided.
            for document in documents:
                OrganizationDocument.objects.create(
                    organizer_profile=organizer_profile, document=document
                )

        send_account_activate_mail(user)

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

        # if user.user_type == UserType.VOLUNTEERS:
        #     if not user.volunteer_profile.is_verified:
        #         raise ValidationError("User is not verified.")

        # Check if the user signed up via social login
        if user.is_social_login:
            raise ValidationError(
                "This account was created using a social login. "
                "Please log in using your social account."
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
        if user.is_social_login:
            raise ValidationError("Password reset is not allowed for social media accounts.")
        send_forgot_password_mail(user)
        return attrs


class ChangePasswordSerializer(BaseEmailSerializer):
    """
    Serializer for handling password change requests.
    Validates the token or OTP and resets the user's password.
    """

    token = serializers.CharField(required=False)
    password = serializers.CharField(required=True)
    old_password = serializers.CharField(required=False)

    def validate(self, attrs):
        """
        Validate the token or OTP and reset the user's password.
        - Checks if the token or OTP is valid and not expired.
        - Marks the token or OTP as used after a successful password reset.
        """
        attrs = super().validate(attrs)
        token = attrs.get("token")
        password = attrs.get("password")
        old_password = attrs.get("old_password")
        if not old_password and not password:
            raise serializers.ValidationError("Invalid params")

        user: User = attrs.get("user")
        if user.is_social_login:
            raise ValidationError("Password reset is not allowed for social media accounts.")

        if old_password:
            if user.check_password(old_password):
                user.set_password(password)
                user.save()
                return attrs

        instance = TokenVerification.objects.filter(
            user=user,
            token=token,
            verification_type=vt.FORGOT_PASSWORD,
            is_used=False,
        ).first()

        if token:
            if not instance or instance.is_expired():
                raise ValidationError("Token is expired, please try again")

            # Mark the OTP or token as used
            instance.is_used = True
            instance.save()

        # Update user's password
        user.password_length = len(password)
        user.set_password(password)
        user.save()

        return attrs


class VerifyAccountOTPSerializer(serializers.Serializer):
    """
    Serializer for handling OTP verification during account activation.
    Validates the OTP provided by the user.
    """

    email = serializers.EmailField(required=True)
    verify_type = serializers.CharField(required=True)
    otp = serializers.CharField(max_length=6, required=True)

    # attribute to hold the token value for the forgot password
    token: str = ""
    user_id: int

    def validate(self, attrs):
        """
        Validate the OTP provided by the user.

        - Checks if the OTP is valid and not expired.
        - Marks the OTP as used after successful verification.
        """
        attrs = super().validate(attrs)
        email = attrs.get("email")
        verify_type = attrs.get("verify_type")
        otp = attrs.get("otp")

        user = User.objects.filter(email=email).last()
        self.user_id = user.id
        if not user:
            raise ValidationError(f"User with email '{email}' does not exist")

        otp_db = OTPVerification.objects.filter(
            otp=otp,
            user=user,
            verification_type=(
                vt.ACCOUNT_ACTIVATION if verify_type == "register" else vt.FORGOT_PASSWORD
            ),
        ).last()

        if not otp_db:
            raise ValidationError("Invalid OTP provided")

        if otp_db.is_used:
            raise ValidationError("OTP is already used, please resend again.")

        if otp_db.is_expired():
            raise ValidationError(f"'{otp_db.otp}' OTP is expired, please try again")

        # Mark the OTP as used
        otp_db.is_used = True
        otp_db.save()

        if verify_type == "register":
            self.verify_registraion_otp(user)
        else:
            self.verify_change_password_otp(user)

        return attrs

    def verify_change_password_otp(self, user):
        token = TokenVerification.objects.create(
            user=user, verification_type=vt.FORGOT_PASSWORD
        )
        self.token = token.token

    def verify_registraion_otp(self, user):
        user.is_active = True
        user.save()

        # Delete existing token and generate a new one
        Token.objects.filter(user=user).delete()
        auth_token = Token.objects.create(user=user)
        self.token = auth_token.key


class ResendOtpSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    resend_type = serializers.CharField(required=True)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        email = attrs.get("email")
        resend_type = attrs.get("resend_type")
        user = User.objects.filter(email=email).first()

        if not user:
            raise ValidationError(
                {
                    "status": False,
                    "message": f"User with email '{email}' does not exist",
                }
            )

        if resend_type == "register":
            self.resend_otp_for_registration(user)
        else:
            self.resend_otp_for_password(user)

        return attrs

    def resend_otp_for_password(self, user):
        send_forgot_password_mail(user)

    def resend_otp_for_registration(self, user):
        if user.is_active:
            raise ValidationError({"status": False, "message": "User is already active."})

        send_account_activate_mail(user)


class AccountInfoSerializer(serializers.ModelSerializer):
    # This field is computed using CustomUser.get_full_name()
    full_name = serializers.SerializerMethodField(read_only=True)
    profile_pic = serializers.ImageField(allow_empty_file=True, required=False)
    email = serializers.EmailField(required=False)

    class Meta:
        model = User
        fields = [
            "id",
            "profile_pic",
            "first_name",
            "last_name",
            "full_name",
            "email",
            "phone_number",
            "password",
            "manual_id",
            "user_type",
            "password_length",
        ]
        extra_kwargs = {
            # Mark these fields as read-only to prevent editing.
            "password": {"read_only": True},
            "manual_id": {"read_only": True},
            "user_type": {"read_only": True},
        }

    def get_full_name(self, obj):
        return obj.get_full_name()

    def to_representation(self, instance):
        """Override to customize the profile_pic field in the response."""
        # Get the default representation
        representation = super().to_representation(instance)

        # Get the request from context
        request = self.context.get("request")

        # Customize profile_pic based on your get_profile_pic logic
        if instance.is_social_login:
            if instance.profile_pic:
                representation["profile_pic"] = (
                    request.build_absolute_uri(instance.profile_pic.url)
                    if request
                    else instance.profile_pic.url
                )
            elif instance.social_profile_pic_url:
                representation["profile_pic"] = instance.social_profile_pic_url
            else:
                representation["profile_pic"] = None
        else:
            if instance.profile_pic:
                representation["profile_pic"] = (
                    request.build_absolute_uri(instance.profile_pic.url)
                    if request
                    else instance.profile_pic.url
                )
            else:
                representation["profile_pic"] = None

        return representation


class SocialAuthSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(validators=[])  # Remove unique validator for email
    is_new_user = serializers.SerializerMethodField(read_only=True)
    manual_id = serializers.CharField(read_only=True)
    organization_id = serializers.IntegerField(write_only=True, required=False)
    # Write-only field to optionally accept volunteer's is_verified status
    volunteer_is_verified = serializers.BooleanField(required=False, write_only=True)
    # Read-only field to output volunteer profile's is_verified status in the response
    is_verified = serializers.SerializerMethodField(read_only=True)

    # New optional fields for volunteers
    nickname = serializers.CharField(required=False, allow_blank=True)
    gender = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="gender"),
        write_only=True,
        required=False,
    )
    gender_display = serializers.SerializerMethodField()

    dob = serializers.DateField(required=False, allow_null=True)
    phone_number = serializers.CharField(required=False, allow_blank=True)

    # New optional fields for organizations
    organizer_type = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="org_type"),
        write_only=True,
        required=False,
    )
    organizer_type_display = serializers.SerializerMethodField()

    registration_number = serializers.CharField(required=False, allow_blank=True)
    license_number = serializers.CharField(required=False, allow_blank=True)
    documents = serializers.ListField(
        child=serializers.FileField(), required=False, write_only=True
    )

    social_profile_pic_url = serializers.URLField(required=False, allow_null=True)

    latitude = serializers.FloatField(required=False)
    longitude = serializers.FloatField(required=False)

    class Meta:
        model = User
        fields = (
            "id",
            "first_name",
            "last_name",
            "email",
            "social_profile_pic_url",
            "social_media_id",
            "social_media_provider",
            "user_type",
            "manual_id",
            "is_new_user",
            "organization_id",
            "nickname",
            "gender",
            "gender_display",
            "dob",
            "phone_number",
            "organizer_type",
            "organizer_type_display",
            "registration_number",
            "license_number",
            "documents",
            "volunteer_is_verified",
            "is_verified",
            "latitude",
            "longitude",
        )
        extra_kwargs = {
            "social_profile_pic_url": {"required": False},
            "social_media_id": {"required": False},
            "social_media_provider": {"required": True},
            "user_type": {"required": False, "allow_null": True},
        }

    def get_gender_display(self, obj):
        """Return the serialized gender details from VolunteerProfile."""
        if hasattr(obj, "volunteer_profile") and obj.volunteer_profile._gender:
            return MasterChoiceSerializer(obj.volunteer_profile._gender).data
        return None

    def get_organizer_type_display(self, obj):
        """Return the serialized `_organizer_type` details from OrganizationProfile."""
        if hasattr(obj, "organizer_profile") and obj.organizer_profile._organizer_type:
            return MasterChoiceSerializer(obj.organizer_profile._organizer_type).data
        return None

    def to_representation(self, instance):
        """Override to include absolute URL for profile_pic
        and conditionally include profile details."""
        ret = super().to_representation(instance)
        request = self.context.get("request")

        if instance.is_social_login:
            if instance.profile_pic:
                ret["profile_pic"] = (
                    request.build_absolute_uri(instance.profile_pic.url)
                    if request
                    else instance.profile_pic.url
                )
            elif instance.social_profile_pic_url:
                ret["profile_pic"] = instance.social_profile_pic_url  # Use social profile URL
        else:
            # For normal login, always return profile_pic if available
            if instance.profile_pic:
                ret["profile_pic"] = (
                    request.build_absolute_uri(instance.profile_pic.url)
                    if request
                    else instance.profile_pic.url
                )

        # Include additional details based on user type
        if instance.user_type == UserType.VOLUNTEERS and hasattr(
            instance, "volunteer_profile"
        ):
            ret["volunteer"] = {
                "id": instance.volunteer_profile.id,
                "organization_id": instance.volunteer_profile.organization.id
                if instance.volunteer_profile.organization
                else None,
                "is_verified": instance.volunteer_profile.is_verified,
                "is_public": instance.volunteer_profile.is_public,
            }
        elif instance.user_type == UserType.ORGANIZATIONS and hasattr(
            instance, "organizer_profile"
        ):
            ret["organization"] = {
                "id": instance.organizer_profile.id,
                "organization_status": instance.organizer_profile.organization_status,
            }

        return ret

    def get_is_verified(self, obj):
        """Return the is_verified flag from the volunteer profile
        if the user is a volunteer."""
        if obj.user_type == UserType.VOLUNTEERS and hasattr(obj, "volunteer_profile"):
            return obj.volunteer_profile.is_verified
        return None

    def get_is_new_user(self, obj):
        return getattr(obj, "_is_new_user", False)

    def get_token(self, obj):
        return obj.auth_token if hasattr(obj, "auth_token") else None

    def validate_email(self, value):
        return value.lower()

    def validate(self, data):
        # For new users, make user_type required
        email = data.get("email")
        user_type = data.get("user_type")

        # Check if user exists
        user = User.objects.filter(email=email).first()
        if not user and user_type is None:
            raise serializers.ValidationError(
                {"user_type": "This field is required for new users."}
            )

        return data

    def create(self, validated_data):
        email = validated_data.get("email")
        user_type = validated_data.get("user_type")
        volunteer_is_verified = validated_data.pop("volunteer_is_verified", False)  # noqa
        organization_id = validated_data.pop("organization_id", None)
        profile_pic = validated_data.pop("social_profile_pic_url", None)

        volunteer_data = {
            "nickname": validated_data.pop("nickname", ""),
            "_gender": validated_data.pop("gender", None),
        }

        organization_data = {
            "_organizer_type": validated_data.pop("organizer_type", None),
            "registration_number": validated_data.pop("registration_number", ""),
            "license_number": validated_data.pop("license_number", ""),
            "latitude": validated_data.pop("latitude", None),
            "longitude": validated_data.pop("longitude", None),
            "documents": validated_data.pop("documents", []),
        }

        user = User.objects.filter(email=email).first()
        if user:
            if not user.is_social_login:
                raise serializers.ValidationError(
                    {
                        "error": (
                            "This email is already registered with password authentication."
                            "Please log in with your credentials."
                        )
                    }
                )

            if user.social_media_id != validated_data.get("social_media_id"):
                raise serializers.ValidationError(
                    {
                        "social_media_id": (
                            "This social media ID is already registered "
                            "with another account."
                        )
                    }
                )

            # For existing users, don't validate user_type change if it's null
            if (
                "user_type" in validated_data
                and validated_data["user_type"] is not None
                and user.user_type != user_type
            ):
                raise serializers.ValidationError(
                    {"user_type": "You cannot change your user type after registration."}
                )
            # Update existing user
            user.first_name = validated_data.get("first_name", user.first_name)
            user.last_name = validated_data.get("last_name", user.last_name)
            user.social_media_id = validated_data.get("social_media_id", user.social_media_id)
            user.social_media_provider = validated_data.get(
                "social_media_provider", user.social_media_provider
            )
            # user.user_type = validated_data.get("user_type", user.user_type)

            if profile_pic:
                if not user.profile_pic:
                    user.social_profile_pic_url = profile_pic

            user.last_login = now()
            user.save()
            user._is_new_user = False
        else:
            base_username = email.split("@")[0]
            username = base_username
            while User.objects.filter(username=username).exists():
                username = f"{base_username}{random.randint(100, 999)}"
            validated_data["username"] = username
            validated_data["is_social_login"] = True
            validated_data["last_login"] = now()

            user = User.objects.create_user(**validated_data)
            user._is_new_user = True

            if profile_pic:
                user.social_profile_pic_url = profile_pic

            user.save()

        # Create or update VolunteerProfile
        if user_type == UserType.VOLUNTEERS:
            volunteer_profile, created = VolunteerProfile.objects.get_or_create(user=user)
            for attr, value in volunteer_data.items():
                setattr(volunteer_profile, attr, value)
            volunteer_profile.organization = organization_id
            volunteer_profile.is_public = True
            volunteer_profile.save()
        # Create or update OrganizationProfile
        elif user_type == UserType.ORGANIZATIONS:
            org_profile, created = OrganizationProfile.objects.get_or_create(user=user)
            for attr, value in organization_data.items():
                if attr != "documents":  # Skip documents field
                    setattr(org_profile, attr, value)
            org_profile.save()

            # Store organization documents
            if organization_data["documents"]:
                OrganizationDocument.objects.bulk_create(
                    [
                        OrganizationDocument(organizer_profile=org_profile, document=document)
                        for document in organization_data["documents"]
                    ]
                )
        return user


class CheckUserSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, value):
        """Check if the email exists in the database."""
        is_new_user = not User.objects.filter(email=value).exists()
        return {"email": value, "is_new_user": is_new_user}


class InterestSerializer(serializers.ModelSerializer):
    class Meta:
        model = Interest
        fields = ["id", "name_en", "name_ar"]
