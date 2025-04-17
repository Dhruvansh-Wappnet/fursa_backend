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
    profile_pic = serializers.ImageField(required=False)
    is_social_login = serializers.BooleanField(read_only=True)
    volunteer_is_verified = serializers.BooleanField(required=False, write_only=True)
    is_verified = serializers.SerializerMethodField(read_only=True)
    user_type = serializers.ChoiceField(choices=UserType.choices, required=False)
    nickname = serializers.CharField(required=False, write_only=True)
    gender = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="gender"),
        write_only=True,
        required=False,
    )
    gender_display = serializers.SerializerMethodField()
    organization_id = serializers.IntegerField(write_only=True, required=False)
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
    # Added country_code and replaced dob with birth_year
    country_code = serializers.CharField(max_length=5, required=False)
    birth_year = serializers.IntegerField(required=False)
    nationality = serializers.CharField(required=False)  # Add nationality field

    class Meta:
        model = User
        fields = [
            "id",
            "first_name",
            "last_name",
            "birth_year",  # Replaced dob
            "email",
            "password",
            "phone_number",
            "country_code",  # Added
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
            "nationality",  # Add nationality
        ]
        extra_kwargs = {
            "password": {"write_only": True, "required": False},
            "first_name": {"required": False},
            "last_name": {"required": False},
            "birth_year": {"required": False},  # Updated from dob
            "email": {"required": False},
            "phone_number": {"required": False},
            "country_code": {"required": False},  # Added
            "profile_pic": {"required": False},
            "nationality": {"required": False},  # Add nationality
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
                ret["profile_pic"] = instance.social_profile_pic_url
        else:
            if instance.profile_pic:
                ret["profile_pic"] = (
                    request.build_absolute_uri(instance.profile_pic.url)
                    if request
                    else instance.profile_pic.url
                )
        if instance.user_type != UserType.VOLUNTEERS:
            ret.pop("is_verified", None)
        return ret

    def get_is_verified(self, obj):
        """Return the flag from the volunteer profile if the user is a volunteer."""
        if obj.user_type == UserType.VOLUNTEERS and hasattr(obj, "volunteer_profile"):
            return obj.volunteer_profile.is_verified
        return None

    def validate(self, attrs):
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
        volunteer_is_verified = validated_data.pop("volunteer_is_verified", False)
        # Extract new fields
        birth_year = validated_data.pop("birth_year", None)
        country_code = validated_data.pop("country_code", None)
        nationality = validated_data.pop("nationality", None)  # Extract nationality
        validated_data["is_active"] = False

        user = User.objects.create_user(**validated_data, user_type=user_type)
        user.manual_id = generate_manual_id()
        # Set new fields
        user.birth_year = birth_year
        user.country_code = country_code
        user.nationality = nationality  # Set nationality
        user.save()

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
            for document in documents:
                OrganizationDocument.objects.create(
                    organizer_profile=organizer_profile, document=document
                )

        send_account_activate_mail(user)
        return user


class BaseEmailSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)

    def validate(self, attrs):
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
    password = serializers.CharField(required=True)
    is_opportunity = serializers.BooleanField(required=False)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        user: User = attrs.get("user")
        password = attrs.get("password")
        is_opportunity = attrs.get("is_opportunity", False)
        if user.is_social_login:
            raise ValidationError(
                "This account was created using a social login. "
                "Please log in using your social account."
            )
        if is_opportunity:
            # if organization then please don't allow to login
            if user.user_type != UserType.VOLUNTEERS:
                raise ValidationError("Only volunteers are allowed to login.")
        credentials = {"username": user.email, "password": password}
        user = authenticate(request=None, **credentials)
        if not user:
            raise ValidationError("Invalid password.")
        return attrs


class ForgotPasswordSerializer(BaseEmailSerializer):
    def validate(self, attrs):
        attrs = super().validate(attrs)
        user = attrs.pop("user")
        if user.is_social_login:
            raise ValidationError("Password reset is not allowed for social media accounts.")
        send_forgot_password_mail(user)
        return attrs


class ChangePasswordSerializer(BaseEmailSerializer):
    token = serializers.CharField(required=False)
    password = serializers.CharField(required=True)
    old_password = serializers.CharField(required=False)

    def validate(self, attrs):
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
            instance.is_used = True
            instance.save()
        user.password_length = len(password)
        user.set_password(password)
        user.save()
        return attrs


class VerifyAccountOTPSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    verify_type = serializers.CharField(required=True)
    otp = serializers.CharField(max_length=6, required=True)
    token: str = ""
    user_id: int

    def validate(self, attrs):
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
                {"status": False, "message": f"User with email '{email}' does not exist"}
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
    full_name = serializers.SerializerMethodField(read_only=True)
    profile_pic = serializers.ImageField(allow_empty_file=True, required=False)
    email = serializers.EmailField(required=False)
    # Added country_code and replaced dob with birth_year
    country_code = serializers.CharField(required=False)
    birth_year = serializers.IntegerField(required=False)
    nationality = serializers.CharField(required=False)  # Add nationality field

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
            "country_code",  # Added
            "birth_year",  # Replaced dob
            "password",
            "manual_id",
            "user_type",
            "password_length",
            "nationality",  # Add nationality
        ]
        extra_kwargs = {
            "password": {"read_only": True},
            "manual_id": {"read_only": True},
            "user_type": {"read_only": True},
            "birth_year": {"required": False},  # Added
            "country_code": {"required": False},  # Added
            "nationality": {"required": False},  # Add nationality
        }

    def get_full_name(self, obj):
        return obj.get_full_name()

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        request = self.context.get("request")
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
    email = serializers.EmailField(validators=[])
    is_new_user = serializers.SerializerMethodField(read_only=True)
    manual_id = serializers.CharField(read_only=True)
    organization_id = serializers.IntegerField(write_only=True, required=False)
    volunteer_is_verified = serializers.BooleanField(required=False, write_only=True)
    is_verified = serializers.SerializerMethodField(read_only=True)
    nickname = serializers.CharField(required=False, allow_blank=True)
    gender = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="gender"),
        write_only=True,
        required=False,
    )
    gender_display = serializers.SerializerMethodField()
    # Replaced dob with birth_year
    birth_year = serializers.IntegerField(required=False, allow_null=True)
    phone_number = serializers.CharField(required=False, allow_blank=True)
    # Added country_code
    country_code = serializers.CharField(max_length=5, required=False, allow_blank=True)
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
    nationality = serializers.CharField(required=False)  # Add nationality field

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
            "birth_year",  # Replaced dob
            "phone_number",
            "country_code",  # Added
            "organizer_type",
            "organizer_type_display",
            "registration_number",
            "license_number",
            "documents",
            "volunteer_is_verified",
            "is_verified",
            "latitude",
            "longitude",
            "nationality",  # Add nationality
        )
        extra_kwargs = {
            "social_profile_pic_url": {"required": False},
            "social_media_id": {"required": False},
            "social_media_provider": {"required": True},
            "user_type": {"required": False, "allow_null": True},
            "birth_year": {"required": False},  # Updated
            "country_code": {"required": False},  # Added
            "nationality": {"required": False},  # Add nationality
        }

    def get_gender_display(self, obj):
        if hasattr(obj, "volunteer_profile") and obj.volunteer_profile._gender:
            return MasterChoiceSerializer(obj.volunteer_profile._gender).data
        return None

    def get_organizer_type_display(self, obj):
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
                ret["profile_pic"] = instance.social_profile_pic_url
        else:
            if instance.profile_pic:
                ret["profile_pic"] = (
                    request.build_absolute_uri(instance.profile_pic.url)
                    if request
                    else instance.profile_pic.url
                )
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
        email = data.get("email")
        user_type = data.get("user_type")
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
        # Extract new fields
        birth_year = validated_data.pop("birth_year", None)
        country_code = validated_data.pop("country_code", None)
        nationality = validated_data.pop("nationality", None)  # Extract nationality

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
                            "This social media ID is already registered with another account."
                        )
                    }
                )
            if (
                "user_type" in validated_data
                and validated_data["user_type"] is not None
                and user.user_type != user_type
            ):
                raise serializers.ValidationError(
                    {"user_type": "You cannot change your user type after registration."}
                )
            user.first_name = validated_data.get("first_name", user.first_name)
            user.last_name = validated_data.get("last_name", user.last_name)
            user.social_media_id = validated_data.get("social_media_id", user.social_media_id)
            user.social_media_provider = validated_data.get(
                "social_media_provider", user.social_media_provider
            )
            if profile_pic and not user.profile_pic:
                user.social_profile_pic_url = profile_pic
            # Update new fields
            user.birth_year = birth_year
            user.country_code = country_code
            user.nationality = nationality  # Set nationality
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
            # Set new fields
            user.birth_year = birth_year
            user.country_code = country_code
            user.nationality = nationality  # Set nationality
            user.save()

        if user_type == UserType.VOLUNTEERS:
            volunteer_profile, created = VolunteerProfile.objects.get_or_create(user=user)
            for attr, value in volunteer_data.items():
                setattr(volunteer_profile, attr, value)
            volunteer_profile.organization = organization_id
            volunteer_profile.is_public = True
            volunteer_profile.save()
        elif user_type == UserType.ORGANIZATIONS:
            org_profile, created = OrganizationProfile.objects.get_or_create(user=user)
            for attr, value in organization_data.items():
                if attr != "documents":
                    setattr(org_profile, attr, value)
            org_profile.save()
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
        is_new_user = not User.objects.filter(email=value).exists()
        return {"email": value, "is_new_user": is_new_user}


class InterestSerializer(serializers.ModelSerializer):
    class Meta:
        model = Interest
        fields = ["id", "name_en", "name_ar"]
